# Окружение для запуска игры на NixOS: компилятор (pymunk) и библиотеки для pyglet
{ pkgs ? import <nixpkgs> {} }:
pkgs.mkShell {
  packages = [ pkgs.python3 ];
  # pyglet 2.1 не понимает FFmpeg 8 (музыка в 24-битном WAV идёт через FFmpeg),
  # а из ./lib он берёт библиотеки раньше системных
  shellHook = "ln -sfn ${pkgs.ffmpeg_6.lib}/lib lib";
  LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath (with pkgs; [
    stdenv.cc.cc.lib zlib libGL libGLU libx11 libxext libxrandr libxi
    libxinerama libxcursor libxxf86vm fontconfig freetype openal libpulseaudio
  ]);
}
