{
  description = "Mesale Play: every game you have in one fullscreen library for gamepads";

  # The same nixpkgs as Mesale OS, which takes this flake as an input
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      # PyYAML reads Bottles' files; Debian's python3-yaml on Mesale OS
      python = pkgs.python3.withPackages (ps: [ ps.pyyaml ]);

      # The files Mesale Play installs, laid out as on the system. Mesale OS copies this
      # tree into its mesale-play Debian package.
      tree = pkgs.runCommand "mesale-play-tree" { } ''
        mkdir -p $out/usr/lib/mesale
        cp -r --no-preserve=mode ${./play} $out/usr/lib/mesale/play
        install -Dm644 ${./data/org.mesale.Play.desktop} $out/usr/share/applications/org.mesale.Play.desktop
        install -Dm644 ${./data/org.mesale.Play.svg} $out/usr/share/icons/hicolor/scalable/apps/org.mesale.Play.svg
      '';
    in
    {
      packages.${system} = {
        inherit tree;
        default = tree;
      };

      checks.${system}.tests = pkgs.runCommand "mesale-play-tests" { nativeBuildInputs = [ python ]; } ''
        cd ${./.}
        for f in play/*.py play/sources/*.py tests/*.py; do
          python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' "$f"
        done
        HOME=$TMPDIR python3 -m unittest discover -s tests
        touch $out
      '';

      formatter.${system} = pkgs.nixfmt-rfc-style;
    };
}
