# EL ENTORNO DE DESARROLLO DEL CAD, AISLADO. Todo lo que se baja va con versión fija y su suma verificada: la imagen
# base por digest, Node y rustup contra la suma publicada por su proyecto. Lo que corre adentro (npm, pip, cargo) no ve
# las claves, el correo ni los archivos de la máquina; sólo la carpeta del repositorio.
# Uso y motivos: docs/general-seguridad.md.
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3

# compilador y enlazador para Rust; git para trabajar; nada más
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git xz-utils build-essential pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Node, el mismo que en local y en el CI, contra SHASUMS256.txt de nodejs.org
ARG NODE_VERSION=22.23.1
RUN set -eu; \
    arch="$(dpkg --print-architecture)"; \
    case "$arch" in \
      amd64) n=x64;   s=9749e988f437343b7fa832c69ded82a312e41a03116d766797ac14f6f9eee578 ;; \
      arm64) n=arm64; s=0294e8b915ab75f92c7513d2fcb830ae06e10684e6c603e99a87dbf8835389c1 ;; \
      *) echo "arquitectura sin soporte: $arch"; exit 1 ;; \
    esac; \
    curl -fsSLo /tmp/node.tar.xz "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${n}.tar.xz"; \
    echo "$s  /tmp/node.tar.xz" | sha256sum -c -; \
    tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 --no-same-owner \
        --exclude CHANGELOG.md --exclude LICENSE --exclude README.md; \
    rm /tmp/node.tar.xz; \
    node --version

# un usuario común, sin sudo
RUN useradd --create-home --uid 1000 --shell /bin/bash cad
USER cad
ENV RUSTUP_HOME=/home/cad/.rustup \
    CARGO_HOME=/home/cad/.cargo \
    PATH=/home/cad/.cargo/bin:$PATH \
    npm_config_ignore_scripts=true \
    PIP_ONLY_BINARY=:all: \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Rust 1.93.1 (el de local) con el destino WebAssembly, y wasm-bindgen-cli con la MISMA versión que el crate
ARG RUSTUP_VERSION=1.29.3
RUN set -eu; \
    arch="$(uname -m)"; \
    case "$arch" in \
      x86_64)  s=b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55 ;; \
      aarch64) s=9f608c142e0e38a78957d0661ba1dfaf0b6fb37184cfaa4b9a0aa57af6184282 ;; \
      *) echo "arquitectura sin soporte: $arch"; exit 1 ;; \
    esac; \
    curl -fsSLo /tmp/rustup-init "https://static.rust-lang.org/rustup/archive/${RUSTUP_VERSION}/${arch}-unknown-linux-gnu/rustup-init"; \
    echo "$s  /tmp/rustup-init" | sha256sum -c -; \
    chmod +x /tmp/rustup-init; \
    /tmp/rustup-init -y --no-modify-path --profile minimal --default-toolchain 1.93.1 --target wasm32-unknown-unknown; \
    rm /tmp/rustup-init; \
    cargo install wasm-bindgen-cli --version 0.2.100 --locked; \
    rm -rf "$CARGO_HOME/registry"

WORKDIR /workspaces
