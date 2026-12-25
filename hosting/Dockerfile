FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 NAILONG_DISABLE_CAMERA=1 NAILONG_DISABLE_MEDIAPIPE=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 fonts-noto-cjk && rm -rf /var/lib/apt/lists/*
COPY game.part* /tmp/game/
RUN python -c "import glob,zipfile; from pathlib import Path; p=Path('/tmp/game.zip'); f=p.open('wb'); [f.write(Path(x).read_bytes()) for x in sorted(glob.glob('/tmp/game/game.part*'))]; f.close(); zipfile.ZipFile(p).extractall('/app')" && rm -rf /tmp/game /tmp/game.zip
COPY hosting/apply_light_patch.py ./hosting/apply_light_patch.py
RUN python hosting/apply_light_patch.py
RUN python -m pip install --no-cache-dir -r requirements-trial.txt
COPY hosting/public_trial.py ./hosting/public_trial.py
CMD ["sh", "-c", "exec uvicorn hosting.public_trial:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log"]
