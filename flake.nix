{
  description = "Development environment for Credit Scoring Automation";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { nixpkgs, ... }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
    in
    {
      devShells = nixpkgs.lib.genAttrs systems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          ruffLibraries = pkgs.lib.makeLibraryPath [
            pkgs.glibc
            pkgs.stdenv.cc.cc.lib
          ];
          patchVenvRuff = pkgs.writeShellScriptBin "patch-venv-ruff" ''
            exec ${pkgs.patchelf}/bin/patchelf \
              --set-interpreter "${pkgs.stdenv.cc.bintools.dynamicLinker}" \
              --add-rpath "${ruffLibraries}" \
              "''${VIRTUAL_ENV:?Activate the project venv first}/bin/ruff"
          '';
        in
        {
          default = pkgs.mkShellNoCC {
            packages = [
              pkgs.git
              pkgs.python312
              pkgs.sqlite
            ]
            ++ pkgs.lib.optional pkgs.stdenv.hostPlatform.isLinux patchVenvRuff;

            # PyPI gRPC wheels need the C++ runtime when loaded by Nix Python.
            shellHook = pkgs.lib.optionalString pkgs.stdenv.hostPlatform.isLinux ''
              export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath [ pkgs.stdenv.cc.cc.lib ]}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
            '';
          };
        }
      );
    };
}
