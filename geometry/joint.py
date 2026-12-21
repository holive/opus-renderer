"""Local bundle adjustment for Bob cameras and metric, optionally tied landmarks."""
import numpy as np

from bob_review import camera


def _landmarks(points):
    """Give each free coordinate one variable and one prior, even across ties."""
    xyz = np.empty((len(points), 3))
    indices = np.full(xyz.shape, -1, dtype=int)
    groups, priors, observations = {}, [], []
    for i, (name, point) in enumerate(points.items()):
        if not isinstance(point, dict) or set(point) - {'xyz', 'sigma', 'groups', 'pixels'}:
            raise ValueError(f'{name}: expected xyz, pixels and optional sigma and groups')
        start = np.asarray(point.get('xyz'), dtype=float)
        sigma = np.asarray(point.get('sigma', [0]*3), dtype=float)
        labels = point.get('groups', [None]*3)
        if (start.shape != (3,) or sigma.shape != (3,) or (sigma < 0).any()
                or not np.isfinite([start, sigma]).all()
                or not isinstance(labels, (list, tuple)) or len(labels) != 3):
            raise ValueError(f'{name}: use three finite coordinates, nonnegative sigmas and three group labels')
        xyz[i] = start
        for axis, label in enumerate(labels):
            if label is not None:
                if not isinstance(label, str) or not label.strip():
                    raise ValueError(f'{name}: group labels must be nonempty strings or null')
                key = axis, label
                if key in groups:
                    j, group_sigma = groups[key]
                    if (start[axis], sigma[axis]) != (xyz[j, axis], group_sigma):
                        raise ValueError(f'{name}: inconsistent coordinate or sigma for group {label}')
                    indices[i, axis] = indices[j, axis]
                    continue
                groups[key] = i, sigma[axis]
            if sigma[axis] > 0:
                indices[i, axis] = len(priors)
                priors.append((start[axis], sigma[axis]))
        pixels = point.get('pixels')
        if not isinstance(pixels, dict) or not pixels:
            raise ValueError(f'{name}: supply observed pixels by camera')
        for view, uv in pixels.items():
            if np.shape(uv) != (2,):
                raise ValueError(f'{name}: use a pixel pair for {view}')
            observations.append((i, view, uv))
    return xyz, indices, np.array(priors).reshape(-1, 2), observations


def refine(cameras, sizes, points, *, fixed=(), pixel_sigma=2.0, lock_lens=False):
    """Jointly fit poses and landmarks. All lengths and prior sigmas are metres.

    Shifts, orthographic views and named fixed views stay fixed. Each free
    perspective has six pose parameters and, unless locked, a focal length.
    A missing or zero sigma locks an axis.
    Equal group labels on the same axis share a single coordinate and prior.
    point_std_m is a local linearized estimate conditional on these assumptions,
    including the supplied noise and priors. It excludes systematic errors.
    """
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation

    if not isinstance(points, dict) or not points:
        raise ValueError('Supply a nonempty map of named landmarks')
    if not np.isfinite(pixel_sigma) or pixel_sigma <= 0:
        raise ValueError('Use a finite positive pixel_sigma')
    if isinstance(fixed, str):
        raise ValueError('Supply a collection of camera names in fixed')
    fixed = set(fixed)
    if fixed - cameras.keys():
        raise ValueError('Supply known camera names in fixed')
    xyz, indices, priors, observations = _landmarks(points)
    names = list(dict.fromkeys(view for _, view, _ in observations))
    if set(names) - cameras.keys() or set(names) - sizes.keys():
        raise ValueError('Every observation needs a known camera and image size')
    sizes_xy = np.asarray([sizes[n] for n in names], dtype=float)
    if (sizes_xy.shape != (len(names), 2) or not np.isfinite(sizes_xy).all()
            or (sizes_xy <= 0).any()):
        raise ValueError('Use positive upright image sizes [width,height]')
    lookup = {name: i for i, name in enumerate(names)}
    rows = np.array([row for row, _, _ in observations])
    views = np.array([lookup[n] for _, n, _ in observations])
    pixels = np.array([uv for _, _, uv in observations], dtype=float)
    if not ((pixels >= 0) & (pixels < sizes_xy[views])).all():
        raise ValueError('Observed pixel outside the upright image')

    params, ortho = zip(*(camera(cameras[n]) for n in names))
    moving = [i for i, n in enumerate(names) if n not in fixed and not ortho[i]]
    for i in moving:
        mask = views == i
        for anchors in (pixels[mask], xyz[rows[mask]]):
            if len(np.unique(anchors, axis=0)) < 4 or np.linalg.matrix_rank(anchors - anchors[0]) < 2:
                raise ValueError(f'{names[i]}: need four distinct non-collinear anchors')
    lens = [] if lock_lens else [float(cameras[names[i]]['lens']) for i in moving]
    if any(not 1 <= mm <= 1000 for mm in lens):
        raise ValueError('Use an initial focal length between 1 and 1000 mm')
    lens_start = len(priors) + 6*len(moving)
    initial = np.r_[priors[:, 0], np.zeros(6*len(moving)), np.log(lens)]
    lower = np.full(len(initial), -np.inf)
    upper = np.full(len(initial), np.inf)
    lower[lens_start:] = 0.
    upper[lens_start:] = np.log(1000.)
    if not len(initial) or len(initial) > pixels.size:
        raise ValueError('Need adjustable parameters and enough independent pixel observations')

    # Batch Bob projections across all observations. Rotate the initial camera
    # frames directly so roll and near-vertical directions need no special cases.
    frames = np.array(params)[:, :12].reshape(-1, 4, 3)
    span, sx, sy, near = np.array(params)[views, 12:].T
    width, height = sizes_xy[views].T
    center = np.stack([width*(.5-sx), height*.5+width*sy], axis=1)
    focal = (width/span)[:, None] * [1, -1]
    parallel = np.array(ortho)[views]
    free = indices >= 0

    def unpack(x):
        landmarks = xyz.copy()
        landmarks[free] = x[indices[free]]
        poses = frames.copy()
        if moving:
            delta = x[len(priors):lens_start].reshape(-1, 6)
            poses[moving, 0] += delta[:, :3]
            rotation = Rotation.from_rotvec(delta[:, 3:]).as_matrix()
            poses[moving, 1:] = frames[moving, 1:] @ rotation.transpose(0, 2, 1)
        return landmarks, poses

    def project(x):
        landmarks, poses = unpack(x)
        relative = landmarks[rows] - poses[views, 0]
        local = np.einsum('ijk,ik->ij', poses[views, 1:], relative)
        depth = local[:, 2]
        divisor = np.where(parallel, 1., np.maximum(near, depth))
        if lens:
            scale = np.ones(len(names))
            scale[moving] = np.exp(x[lens_start:]) / lens
            divisor = divisor / scale[views]
        return center + focal * local[:, :2] / divisor[:, None], depth

    def errors(x, *, check_frame=False):
        projected, depth = project(x)
        if not ((near <= depth) & (depth <= 500)).all():
            raise ValueError('Landmark clipped in an observed camera')
        if check_frame and not ((projected >= 0) & (projected < sizes_xy[views])).all():
            raise ValueError('Fitted landmark outside the image')
        return np.max(np.abs(projected - pixels), axis=1)

    def residual(x):
        projected, _ = project(x)
        prior = (x[:len(priors)] - priors[:, 0]) / priors[:, 1]
        return np.concatenate([((projected - pixels)/pixel_sigma).ravel(), prior])

    def loss(z):
        # Soft L1 for image measurements. Keep the metric priors Gaussian.
        s = np.sqrt(1. + z)
        rho = np.array([2*(s-1), 1/s, -.5/s**3])
        rho[0, pixels.size:] = z[pixels.size:]
        rho[1, pixels.size:] = 1.
        rho[2, pixels.size:] = 0.
        return rho

    before = errors(initial)
    fit = least_squares(residual, initial, jac='3-point', x_scale='jac', loss=loss,
                        bounds=(lower, upper))
    if fit.active_mask.any():
        raise ValueError('Joint fit reached a focal length limit. Check anchors and optics')
    if not fit.success:
        raise ValueError('Joint fit failed to converge')
    after = errors(fit.x, check_frame=True)

    # Require the images and hard constraints alone to fix scale, world frame
    # and depth. A finite prior can otherwise hide an arbitrary null space.
    image_jac = fit.jac[:pixels.size]
    norms = np.linalg.norm(image_jac, axis=0)
    singular = np.linalg.svd(image_jac / np.maximum(norms, 1e-12), compute_uv=False)
    if norms.min() <= 1e-6 * norms.max() or singular[-1] < 1e-6 * singular[0]:
        raise ValueError('Degenerate joint fit. Check metric anchors, fixed views and baselines')
    _, s, vt = np.linalg.svd(fit.jac, full_matrices=False)
    if s[-1] <= np.finfo(float).eps * max(fit.jac.shape) * s[0]:
        raise ValueError('Ill-conditioned joint fit. Check prior scales')
    std = np.linalg.norm(vt.T / s, axis=1)
    point_std = np.zeros_like(xyz)
    point_std[free] = std[indices[free]]

    solved, poses = unpack(fit.x)
    updated = dict(cameras)
    lens_std = np.zeros(len(names))
    for k, i in enumerate(moving):
        spec = cameras[names[i]]
        length = np.linalg.norm(np.subtract(spec['target'], spec['eye']))
        eye, _, up, forward = poses[i]
        updated[names[i]] = dict(spec, eye=eye.tolist(), target=(eye+length*forward).tolist(),
                                 up=up.tolist())
        if lens:
            mm = float(np.exp(fit.x[lens_start + k]))
            updated[names[i]]['lens'] = mm
            lens_std[i] = mm * std[lens_start + k]

    def summary(mask):
        return dict(initial_median_px=float(np.median(before[mask])),
                    median_px=float(np.median(after[mask])), max_error_px=float(after[mask].max()))

    diagnostics = {name: dict(count=int((views == i).sum()), refined=i in moving,
                              lens_std_mm=float(lens_std[i]), **summary(views == i))
                   for i, name in enumerate(names)}
    return dict(cameras=updated, points=dict(zip(points, solved.tolist())),
                point_std_m=dict(zip(points, point_std.tolist())), views=diagnostics,
                observations=len(rows), parameters=len(initial), evaluations=fit.nfev,
                condition=float(singular[0]/singular[-1]), **summary(slice(None)))
