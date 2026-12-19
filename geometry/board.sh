set -eu
im=$1
font() {
    if [[ -f /usr/share/fonts/truetype/artifacts/inter/Inter_$1.ttf ]]; then
        echo "/usr/share/fonts/truetype/artifacts/inter/Inter_$1.ttf"
    else
        fc-match -f '%{file}' "$2"
    fi
}
bold=$(font 700Bold 'Inter:style=Bold')
regular=$(font 400Regular Inter)
"$im" -size 2116x1776 xc:'#f7f6f2' -fill '#202a2b' -font "$bold" -pointsize 43 -annotate +56+79 "Opus Interiores    /    $2" -font "$regular" -pointsize 32 -gravity northeast -annotate +56+45 "Estudo em clay     •     ${5:-Blender Workbench}" -gravity northwest \
  frente.png -geometry +56+122 -composite \
  \( esquerda.png -resize 660x496! \) -geometry +56+1140 -composite \
  \( direita.png -resize 660x496! \) -geometry +728+1140 -composite \
  \( detalhe.png -resize 660x496! \) -geometry +1400+1140 -composite \
  -font "$bold" -pointsize 30 -annotate +56+1658 'Vista pela esquerda' -annotate +728+1658 'Vista pela direita' -annotate +1400+1658 "$3" \
  -font "$regular" -fill '#586262' -pointsize 26 -annotate +56+1716 "$4" -depth 8 prancha.png
