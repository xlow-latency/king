# Python + Cursor Agent CLI (`agent`), for running king.py in Docker.
# Build: docker build -t king-sandbox .
#
# Mount project root read-only, then overlay read-write for king.py, king.log, and king.out:
#
# docker run --rm -it --init \
#     -v "/Users/aritrachakraborty/Desktop/chul_machi_hai:/app:ro" \
#     -v "/Users/aritrachakraborty/Desktop/chul_machi_hai/king.py:/app/king.py:rw" \
#     -v "/Users/aritrachakraborty/Desktop/chul_machi_hai/king.log:/app/king.log:rw" \
#     -v "/Users/aritrachakraborty/Desktop/chul_machi_hai/king.out:/app/king.out:rw" \
#     -w /app king-sandbox python king.py
#
# Use --init so PID 1 is a tiny init (not python). Otherwise king.py as PID 1 cannot be
# SIGTERM-replaced by a child without stopping the whole container.
#
# Everything under /app is readable (.env, etc.); only those three paths are writable.

FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV HOME=/root
RUN curl -fsSL https://cursor.com/install | bash

ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app
