# Forjarr — una sola imagen para servidor y nodos (FORJARR_MODE=server|node)
# Dos ffmpeg de linuxserver (NVENC, QSV, VAAPI, x265, SVT-AV1, libvmaf):
#   · el nuevo (rama 9, en el PATH) para todo lo que pueda;
#   · el antiguo (rama 8, en /opt/ff8) para gráficas NVIDIA con driver < 610, que el 9 ya no admite (NVENC API 13.1).
# Al arrancar se prueban los dos y cada equipo usa el que más motores le da (FORJARR_FFMPEG=nuevo|antiguo lo fuerza).
FROM linuxserver/ffmpeg:8.1.2 AS ff8
FROM linuxserver/ffmpeg:9.0.2
COPY --from=ff8 /usr/local /opt/ff8
# el 8 se compiló para Ubuntu 24.04: lleva consigo las pocas librerías del sistema que cambian en la 26.04
COPY --from=ff8 /usr/lib/x86_64-linux-gnu/libxml2.so.2* /usr/lib/x86_64-linux-gnu/libicuuc.so.74* /usr/lib/x86_64-linux-gnu/libicudata.so.74* /opt/ff8/lib/
RUN for b in ffmpeg ffprobe; do printf '#!/bin/sh\nLD_LIBRARY_PATH=/opt/ff8/lib exec /opt/ff8/bin/%s "$@"\n' "$b" > /opt/ff8/$b; chmod +x /opt/ff8/$b; done
RUN apt-get update && apt-get install -y --no-install-recommends python3 procps unar mkvtoolnix && rm -rf /var/lib/apt/lists/*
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
