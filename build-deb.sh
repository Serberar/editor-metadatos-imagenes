#!/bin/bash
# Construye dist/<paquete>_<versión>_all.deb con los datos de version.py y deb.conf.
# El paquete lleva el código tal cual y lo ejecuta el Python del sistema.
set -euo pipefail
cd "$(dirname "$0")"
eval "$(python3 -c 'import shlex, version as v; print(f"PAQUETE={shlex.quote(v.PAQUETE)} VERSION={shlex.quote(v.VERSION)} TITULO={shlex.quote(v.TITULO)} REPO={shlex.quote(v.REPO)}")')"
VENDOR=() ICONO=applications-utilities
source ./deb.conf
pkg=$(mktemp -d)
trap 'rm -rf "$pkg"' EXIT
app=$pkg/usr/share/$PAQUETE
mkdir -p "$app" "$pkg/DEBIAN" "$pkg/usr/bin" "$pkg/usr/share/applications" "$pkg/usr/share/doc/$PAQUETE"
cp -r "${ARCHIVOS[@]}" version.py actualizar.py "$app/"
if ((${#VENDOR[@]})); then
    python3 -m pip install --quiet --no-deps --no-compile --target "$app/vendor" "${VENDOR[@]}"
fi
if [[ -f $ICONO ]]; then
    destino=$pkg/usr/share/icons/hicolor/256x256/apps
    mkdir -p "$destino"
    python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).convert("RGBA").resize((256, 256)).save(sys.argv[2])' "$ICONO" "$destino/$PAQUETE.png"
    ICONO=/usr/share/icons/hicolor/256x256/apps/$PAQUETE.png  # ruta directa: GNOME recuerda como ausente un icono recién instalado
fi
if [[ -f LICENSE ]]; then cp LICENSE "$pkg/usr/share/doc/$PAQUETE/copyright"; fi
printf '#!/bin/sh\nexec /usr/bin/python3 /usr/share/%s/%s "$@"\n' "$PAQUETE" "$PRINCIPAL" > "$pkg/usr/bin/$PAQUETE"
cat > "$pkg/usr/share/applications/$PAQUETE.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=$TITULO
Comment=$RESUMEN
Exec=/usr/bin/$PAQUETE${ARGUMENTO:+ $ARGUMENTO}
Icon=$ICONO
Terminal=false
Categories=$CATEGORIAS
${EXTRA_DESKTOP:-}
DESK
cat > "$pkg/DEBIAN/control" <<CTRL
Package: $PAQUETE
Version: $VERSION
Architecture: all
Maintainer: Sergio Bernabé <Serberar@users.noreply.github.com>
Installed-Size: $(du -sk "$pkg/usr" | cut -f1)
Depends: python3 (>= 3.10), pkexec | policykit-1, $DEPENDENCIAS
Section: utils
Priority: optional
Homepage: https://github.com/$REPO
Description: $RESUMEN
CTRL
chmod -R u=rwX,go=rX "$pkg"
chmod 755 "$pkg/usr/bin/$PAQUETE"
mkdir -p dist
dpkg-deb --root-owner-group --build "$pkg" "dist/${PAQUETE}_${VERSION}_all.deb"
