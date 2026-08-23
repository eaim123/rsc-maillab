#!/bin/bash
set -e

PROJECT_DIR="$HOME/rsc-maillab"
VERSION="0.1.0"
ARCH="amd64"

BUILD_ROOT="$PROJECT_DIR/build-deb"
PKG_ROOT="$BUILD_ROOT/rsc-maillab_${VERSION}_${ARCH}"
DIST_DIR="$PROJECT_DIR/dist"

APP_DIR="$PKG_ROOT/opt/rsc-maillab"
BIN_DIR="$PKG_ROOT/usr/bin"
DESKTOP_DIR="$PKG_ROOT/usr/share/applications"
ICON_DIR="$PKG_ROOT/usr/share/icons/hicolor/256x256/apps"
DEBIAN_DIR="$PKG_ROOT/DEBIAN"
WHEEL_DIR="$APP_DIR/wheels"

echo "============================================"
echo "RSC MAILLAB - BUILD DEB"
echo "============================================"

rm -rf "$PKG_ROOT"

mkdir -p \
    "$APP_DIR" \
    "$BIN_DIR" \
    "$DESKTOP_DIR" \
    "$ICON_DIR" \
    "$DEBIAN_DIR" \
    "$WHEEL_DIR" \
    "$DIST_DIR"

echo "===== COPIANDO CÓDIGO ====="

cp -a \
    "$PROJECT_DIR/rsc_maillab" \
    "$APP_DIR/"

echo "===== PREPARANDO DEPENDENCIAS PYTHON ====="

BUILD_VENV="$BUILD_ROOT/.build-venv"

python3 -m venv "$BUILD_VENV"

"$BUILD_VENV/bin/python" \
    -m pip install \
    --upgrade pip

"$BUILD_VENV/bin/python" \
    -m pip download \
    --only-binary=:all: \
    --dest "$WHEEL_DIR" \
    "PySide6==6.11.2" \
    "dnspython==2.8.0"

rm -rf "$BUILD_VENV"

echo "===== LANZADOR ====="

cat > "$BIN_DIR/rsc-maillab" <<'LAUNCHER'
#!/bin/bash

APP_DIR="/opt/rsc-maillab"
PYTHON="$APP_DIR/.venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    echo "ERROR: entorno Python de RSC MailLab no encontrado."
    exit 1
fi

export PYTHONPATH="$APP_DIR"

show_help() {
    cat <<'HELP'
usage: rsc-maillab COMMAND

RSC MailLab - Laboratorio educativo de correo electrónico

Commands:
  start       Iniciar la interfaz gráfica
  status      Mostrar estado de la aplicación
  version     Mostrar versión
  help        Mostrar esta ayuda
HELP
}

case "${1:-}" in
    start)
        shift

        nohup "$PYTHON" \
            -m rsc_maillab.gui.main \
            "$@" \
            >/dev/null 2>&1 &

        PID=$!

        echo "RSC MailLab iniciado en segundo plano (PID: $PID)"
        exit 0
        ;;

    status)
        if pgrep -f \
            "$APP_DIR/.venv/bin/python -m rsc_maillab.gui.main" \
            >/dev/null 2>&1
        then
            echo "RSC MailLab está ejecutándose."
            exit 0
        else
            echo "RSC MailLab no está ejecutándose."
            exit 1
        fi
        ;;

    version)
        exec "$PYTHON" - <<'PYVERSION'
from rsc_maillab.version import __version__
print(f"rsc-maillab {__version__}")
PYVERSION
        ;;

    help|-h|--help|"")
        show_help
        ;;

    *)
        echo "ERROR: comando no reconocido: $1"
        echo
        show_help
        exit 2
        ;;
esac
LAUNCHER

chmod 755 \
    "$BIN_DIR/rsc-maillab"

echo "===== DESKTOP ENTRY ====="

cat > "$DESKTOP_DIR/rsc-maillab.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=RSC MailLab
Comment=Laboratorio educativo de correo electrónico
Exec=rsc-maillab start
Icon=rsc-maillab
Terminal=false
Categories=Network;Education;
StartupNotify=true
DESKTOP

chmod 644 \
    "$DESKTOP_DIR/rsc-maillab.desktop"

echo "===== ICONO ====="

cp \
    "$PROJECT_DIR/rsc_maillab/assets/rsc-maillab.png" \
    "$ICON_DIR/rsc-maillab.png"

chmod 644 \
    "$ICON_DIR/rsc-maillab.png"

echo "===== CONTROL ====="

cat > "$DEBIAN_DIR/control" <<CONTROL
Package: rsc-maillab
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: RSC
Depends: python3, python3-venv, libxcb-cursor0
Description: RSC MailLab
 Laboratorio educativo de correo electrónico con soporte para
 Gmail SMTP, texto plano, HTML, listas, adjuntos y plantillas.
CONTROL

echo "===== POSTINST ====="

cat > "$DEBIAN_DIR/postinst" <<'POSTINST'
#!/bin/sh
set -e

APP_DIR="/opt/rsc-maillab"
VENV="$APP_DIR/.venv"
WHEEL_DIR="$APP_DIR/wheels"

echo "Configurando entorno Python de RSC MailLab..."

if [ ! -x /usr/bin/python3 ]; then
    echo "ERROR: Python 3 no está disponible."
    exit 1
fi

if [ ! -d "$WHEEL_DIR" ]; then
    echo "ERROR: no se encontraron las dependencias de RSC MailLab."
    exit 1
fi

rm -rf "$VENV"

/usr/bin/python3 -m venv "$VENV"

"$VENV/bin/python" \
    -m pip install \
    --no-index \
    --find-links="$WHEEL_DIR" \
    "PySide6==6.11.2" \
    "dnspython==2.8.0"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database \
        /usr/share/applications \
        >/dev/null 2>&1 || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache \
        -q \
        /usr/share/icons/hicolor \
        >/dev/null 2>&1 || true
fi

echo "RSC MailLab configurado con:"
"$VENV/bin/python" --version

exit 0
POSTINST

chmod 755 \
    "$DEBIAN_DIR/postinst"

echo "===== POSTRM ====="

cat > "$DEBIAN_DIR/postrm" <<'POSTRM'
#!/bin/sh
set -e

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q /usr/share/icons/hicolor || true
fi

exit 0
POSTRM

chmod 755 \
    "$DEBIAN_DIR/postrm"

echo "===== PERMISOS ====="

find "$PKG_ROOT" \
    -type d \
    -exec chmod 755 {} \;

echo "===== CONSTRUYENDO DEB ====="

dpkg-deb \
    --build \
    "$PKG_ROOT" \
    "$DIST_DIR/rsc-maillab_${VERSION}_${ARCH}.deb"

echo
echo "============================================"
echo "OK - RSC MAILLAB DEB CREADO"
echo "============================================"

ls -lh \
    "$DIST_DIR/rsc-maillab_${VERSION}_${ARCH}.deb"

echo
echo "===== INFORMACIÓN ====="

dpkg-deb -f \
    "$DIST_DIR/rsc-maillab_${VERSION}_${ARCH}.deb" \
    Package Version Architecture Depends Description

echo
echo "===== CONTENIDO PRINCIPAL ====="

dpkg-deb -c \
    "$DIST_DIR/rsc-maillab_${VERSION}_${ARCH}.deb" | \
grep -E \
'rsc-maillab$|rsc-maillab.desktop$|rsc-maillab.png$|gui/main.py$' \
|| true
