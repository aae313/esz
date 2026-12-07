{
  description = "STM32 Nucleo-F446RE Development";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      system = "x86_64-linux";

      pkgs = import nixpkgs {
        inherit system;
      };
    in
    {
      devShells.${system}.default = pkgs.mkShell {
        packages = with pkgs; [
          gcc-arm-embedded
          cmake
          ninja
          openocd
          stlink
          picocom
          clang-tools
          clang
          usbutils
          glab
        ];
      };
    };
}
