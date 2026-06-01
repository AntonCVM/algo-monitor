# algo-monitor — On-demand observability for cTrader/FTMO trading bot
#
# Pure Nix flake — no venv, no pip.
# Combines ctrader-open-api (from algo-prod) with rich + dash for output.
#
# Usage:  nix develop   (or direnv allow)

{
  description = "On-demand monitoring for cTrader/FTMO trading bot";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  };

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      python = pkgs.python312;

      # ---------------------------------------------------------------
      # PyPI-only packages built from wheels
      # ---------------------------------------------------------------
      # Pinned to exact versions required by ctrader-open-api 0.9.2.

      inputimeout = python.pkgs.buildPythonPackage rec {
        pname = "inputimeout";
        version = "1.0.4";
        format = "wheel";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/97/9c/1646ca469bc2dc299ac393c8d31136c6c22a35ca1e373fa462ac01100d37/inputimeout-1.0.4-py3-none-any.whl";
          hash = "sha256-9OI9J3U8/CUmju/I1So+3EYoCtgx0iZhfFGIJCNHWkM=";
        };
        doCheck = false;
        pythonImportsCheck = [ "inputimeout" ];
      };

      protobuf3 = python.pkgs.buildPythonPackage rec {
        pname = "protobuf";
        version = "3.20.1";
        format = "wheel";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/ef/c8/2e7f7feaf804b7206e6cc8fa3f0f49834a78f7cb127813d2c45e42d5f7bf/protobuf-3.20.1-py2.py3-none-any.whl";
          hash = "sha256-rfxs9px/jFD9JMeTlk7vGPCsMhMVQ52UlFggYShJw4g=";
        };
        doCheck = false;
        pythonImportsCheck = [ "google.protobuf" ];
      };

      twisted24 = python.pkgs.buildPythonPackage rec {
        pname = "twisted";
        version = "24.3.0";
        format = "wheel";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/f8/f3/ff962a66ed957f4b51a669f25f6d0026a51dda1d25e3766a63d9a5aaf81e/twisted-24.3.0-py3-none-any.whl";
          hash = "sha256-A58uakmrUQir2U3hh/qSN3q+WYXHpy1o0K0ma6GermM=";
        };
        dependencies = [
          python.pkgs.zope-interface
          python.pkgs.constantly
          python.pkgs.incremental
          python.pkgs.automat
          python.pkgs.hyperlink
          python.pkgs.attrs
          python.pkgs.typing-extensions
          python.pkgs.idna
        ];
        doCheck = false;
        pythonImportsCheck = [ "twisted" ];
      };

      pyopenssl24 = python.pkgs.buildPythonPackage rec {
        pname = "pyopenssl";
        version = "24.1.0";
        format = "wheel";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/54/a7/2104f674a5a6845b04c8ff01659becc6b8978ca410b82b94287e0b1e018b/pyOpenSSL-24.1.0-py3-none-any.whl";
          hash = "sha256-F+1b5ZNkScVBjRzSaaGp6QgbxUwXrtJytFhWo9Pchq0=";
        };
        dependencies = [ python.pkgs.cryptography ];
        pythonRelaxDeps = [ "cryptography" ];
        nativeBuildInputs = [ python.pkgs.pythonRelaxDepsHook ];
        doCheck = false;
        pythonImportsCheck = [ "OpenSSL" ];
      };

      ctrader-open-api = python.pkgs.buildPythonPackage rec {
        pname = "ctrader-open-api";
        version = "0.9.2";
        format = "wheel";
        src = pkgs.fetchurl {
          url = "https://files.pythonhosted.org/packages/07/4f/5495d4530d20abe9ac025332c0291e6d9370bb725a779085f82918b1fb99/ctrader_open_api-0.9.2-py3-none-any.whl";
          hash = "sha256-3RY9nFkLJkGWFGzD+y49r0LXMxFIq5sV4D36BoXw/FM=";
        };
        dependencies = [
          twisted24
          pyopenssl24
          protobuf3
          python.pkgs.requests  # use nixpkgs version (2.32.x compatible)
          inputimeout
        ];
        # Relax requests pin (0.9.2 pins ==2.32.3, nixpkgs has 2.32.5)
        pythonRelaxDeps = [ "requests" ];
        nativeBuildInputs = [ python.pkgs.pythonRelaxDepsHook ];
        doCheck = false;
        pythonImportsCheck = [ "ctrader_open_api" ];
      };

      # ---------------------------------------------------------------
      # Python environment
      # ---------------------------------------------------------------
      pythonEnv = python.withPackages (ps: [
        # cTrader API client
        ctrader-open-api
        ps.service-identity

        # Data
        ps.pandas
        ps.numpy

        # Terminal output
        ps.rich

        # Web dashboard
        ps.dash
        ps.plotly

        # Configuration
        ps.pyyaml
        ps.python-dotenv
      ]);

    in
    {
      devShells.${system}.default = pkgs.mkShell {
        name = "algo-monitor";

        packages = [
          pythonEnv
          pkgs.ruff
          pkgs.git
          pkgs.railway
        ];

        shellHook = ''
          export PYTHONPATH="$PWD/src:$PYTHONPATH"

          echo ""
          echo "  algo-monitor dev shell ready  (pure Nix)"
          echo "  Python: $(python --version)"
          echo "  Usage:  python scripts/observe.py status"
          echo ""
        '';
      };
    };
}
