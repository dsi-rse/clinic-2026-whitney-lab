# Analysis environment for oncotrace-bench.
#
# Build:  docker build -t oncotrace-bench .
# Run:    docker run --rm -it -v "$PWD":/project oncotrace-bench
#
# The image holds Python 3.12, this package and its pinned dependencies from
# pyproject.toml, the dev tools (ruff, pre-commit, pytest), and git, which the
# provenance helper and its tests call. It does not hold OncoTrace or the GPU
# model server: see "Running in Docker" in README.md.
FROM python:3.12-slim

# git: provenance.build() and check_provenance.py read commits with git.
# make: the Makefile targets.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git make \
    && rm -rf /var/lib/apt/lists/*

# Run as an ordinary user, not root. Root ignores file permissions, which hides
# the group-readability problems that check_provenance.py looks for.
RUN useradd --create-home --uid 1000 clinic

# The project is often mounted from the host, so git sees a different file owner.
RUN git config --system --add safe.directory /project

WORKDIR /project
RUN chown clinic:clinic /project

# pip 25.1 or newer is needed to install the [dependency-groups] dev tools.
RUN pip install --no-cache-dir "pip~=25.3"

# Copy only what the install needs first, so editing other files does not force
# a reinstall of every dependency.
COPY --chown=clinic:clinic pyproject.toml ./
COPY --chown=clinic:clinic src/ src/
RUN pip install --no-cache-dir -e . --group dev

# The rest of the repository, owned by the clinic user so analyses can write
# their results. Mounting the repo at /project with -v replaces this copy with
# your working tree.
COPY --chown=clinic:clinic . .

USER clinic

ENV DATA_DIR=/project/data

CMD ["bash"]
