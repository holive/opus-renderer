"""Check the CLI defaults without compiling Embree or contacting a provider."""
import sys
import unittest
from unittest.mock import patch

import render_v2


class PipelineDefaults(unittest.TestCase):
    def quality(self, *flags):
        argv = ['render_v2.py', 'scene.glb', '--out', 'output', *flags]
        with patch.object(sys, 'argv', argv), patch.object(render_v2, 'render') as render:
            render_v2.main()
        return render.call_args.args[0].quality

    def test_standalone(self):
        self.assertEqual(self.quality(), 'realistic')
        self.assertEqual(self.quality('--panorama'), 'realistic')

    def test_apresentacoes(self):
        for flags in [(), ('--panorama',)]:
            self.assertEqual(self.quality('--pipeline', 'opus-apresentacoes', *flags), 'viewport')

    def test_explicit_mode_wins(self):
        for mode in ['realistic', 'studio', 'viewport']:
            self.assertEqual(self.quality('--quality', mode, '--pipeline', 'opus-apresentacoes'), mode)


if __name__ == '__main__':
    unittest.main()
