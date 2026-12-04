# Forjarr — una sola imagen para servidor y nodos (FORJARR_MODE=server|node)
# ffmpeg 8.0.1 de linuxserver: NVENC, AMF no (Linux), QSV, VAAPI, x265, SVT-AV1, libvmaf.
# Fijado a la rama 8 a propósito: versiones posteriores piden NVENC API 13.1 (drivers NVIDIA muy recientes).
FROM linuxserver/ffmpeg:8.1.2
RUN apt-get update && apt-get install -y --no-install-recommends python3 procps && rm -rf /var/lib/apt/lists/*
COPY forjarr /app/forjarr
WORKDIR /app
ENV FORJARR_CONFIG=/config FORJARR_MODE=server FORJARR_PORT=8108 FORJARR_TMP=/tmp/forjarr \
    NVIDIA_DRIVER_CAPABILITIES=compute,video,utility PYTHONUNBUFFERED=1
VOLUME /config
EXPOSE 8108/tcp 8109/udp
HEALTHCHECK --interval=60s --timeout=10s CMD python3 -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/sesion' % os.environ.get('FORJARR_PORT','8108'), timeout=8)" || [ "$FORJARR_MODE" = "node" ]
LABEL org.opencontainers.image.title="Forjarr" org.opencontainers.image.description="Distributed media transcoding forge (HEVC/AV1) with VMAF quality checks" \
      org.opencontainers.image.source="https://github.com/nemesbak/forjarr" org.opencontainers.image.licenses="GPL-3.0"
ENTRYPOINT ["python3", "-u", "-m", "forjarr"]
