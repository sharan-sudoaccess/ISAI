# Development environment for the source checkout. Install system fonts separately.
{ pkgs ? import <nixpkgs> {} }:
pkgs.mkShell {
  packages = with pkgs; [ python313 uv kitty playerctl fontconfig ];
  LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath (with pkgs; [
    cairo pango glib harfbuzz fribidi libffi gdk-pixbuf fontconfig
  ]);
  UV_PYTHON_DOWNLOADS = "never";
}
