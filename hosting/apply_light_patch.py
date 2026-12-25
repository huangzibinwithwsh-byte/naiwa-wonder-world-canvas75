from pathlib import Path

worker = Path('/app/web/pose-worker.js')
text = worker.read_text()
text = text.replace("/assets/vision/pose_landmarker_full.task", "/assets/vision/pose_landmarker_lite.task")
text = text.replace("try {\n        faceDetector=await vision.FaceLandmarker.createFromOptions", "if (data.lightMode !== true) try {\n        faceDetector=await vision.FaceLandmarker.createFromOptions")
worker.write_text(text)

camera = Path('/app/web/live-camera.js')
text = camera.read_text()
text = text.replace("width: {ideal: 1920}, height: {ideal: 1440}", "width: {ideal: 960, max: 1280}, height: {ideal: 720, max: 960}")
text = text.replace("{type: 'init', handsEnabled: true,drawingActive:Boolean(this.drawingActive)}", "{type: 'init', lightMode: true, handsEnabled: true,drawingActive:Boolean(this.drawingActive)}")
camera.write_text(text)
