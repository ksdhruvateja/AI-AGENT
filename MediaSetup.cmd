@echo off
setlocal
cd /d "%~dp0"
echo Optional NVIDIA media setup. Downloads large third-party models and code.
choice /c YN /m "Continue"
if errorlevel 2 exit /b 1
if not defined OMNI_MODELS set "OMNI_MODELS=%LOCALAPPDATA%\OmniDesk\AI-Models"
set "M=%OMNI_MODELS%"
set "P=%M%\media-env\Scripts\python.exe"
if not exist "%P%" (
 py -3.12 -m venv "%M%\media-env" || goto failed
)
set "PYTHONUTF8=1"
set "HF_HOME=%M%\hf"
"%P%" -m pip install --no-deps -r requirements-media.txt --extra-index-url https://download.pytorch.org/whl/cu126 || goto failed
"%P%" -m pip install --no-deps --upgrade --target "%M%\video-runtime" -r requirements-video.txt || goto failed
"%P%" -m pip install --no-deps --upgrade --target "%M%\talking-local\packages" -r requirements-presenter.txt --extra-index-url https://download.pytorch.org/whl/cu126 || goto failed
"%P%" -c "import torch; assert torch.cuda.is_available(), 'CUDA device unavailable'" || goto failed
"%P%" fetch_media.py || goto failed
"%P%" fetch_presenter.py || goto failed
set "PYTHONPATH=%M%\video-runtime"
"%P%" video_model_install.py "%M%\wan-local" || goto failed
echo Downloads complete. Restart OmniDesk and verify a private preview.
pause
exit /b 0
:failed
echo Media setup stopped. Review the error above.
pause
exit /b 1
