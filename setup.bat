@echo off
setlocal
set "OMNIX_REPO_ROOT=%~dp0"
set "OMNIX_REPO_ROOT=%OMNIX_REPO_ROOT:~0,-1%"

REM ============================================
REM Omnix - Split Runtime Setup Script (Windows)
REM ============================================

if not defined CONDA_ROOT set "CONDA_ROOT=%USERPROFILE%\miniconda3"
set "CONDA_EXE=%CONDA_ROOT%\Scripts\conda.exe"

set "RPG_FLUX_ENV=rpg-flux"
set "RPG_FLUX_PYTHON=%CONDA_ROOT%\envs\rpg-flux\python.exe"

set "RPG_TTS_ENV=rpg-tts"
set "RPG_TTS_PYTHON=%CONDA_ROOT%\envs\rpg-tts\python.exe"

set "RPG_STT_ENV=rpg-stt"
set "RPG_STT_PYTHON=%CONDA_ROOT%\envs\rpg-stt\python.exe"

set "OMNIX_MODELS_ROOT=%OMNIX_REPO_ROOT%\resources\models"
set "OMNIX_LLM_MODELS_DIR=%OMNIX_MODELS_ROOT%\llm"
set "OMNIX_TTS_MODELS_DIR=%OMNIX_MODELS_ROOT%\tts"
set "OMNIX_STT_MODELS_DIR=%OMNIX_MODELS_ROOT%\stt"
set "OMNIX_IMAGE_MODELS_DIR=%OMNIX_MODELS_ROOT%\image"

set "OMNIX_QWEN3_TTS_MODEL_DIR=%OMNIX_TTS_MODELS_DIR%\Qwen3-TTS-12Hz-0.6B-Base"
set "OMNIX_QWEN3_TTS_REPO_ID=Qwen/Qwen3-TTS-12Hz-0.6B-Base"

echo =============================================
echo Omnix - Setup with Split Conda Environments
echo =============================================
echo.
echo This will install all dependencies for:
echo   - Main app + FLUX image generation in %RPG_FLUX_ENV%
echo   - Vendored Qwen3-TTS in %RPG_TTS_ENV%
echo   - Parakeet STT in %RPG_STT_ENV%
echo   - Hermes Agent sidecar setup
echo.
echo Setup will start automatically in 3 seconds...
ping 127.0.0.1 -n 3 -w 1000 >nul

if not exist "%CONDA_EXE%" (
    echo ERROR: conda.exe not found:
    echo   %CONDA_EXE%
    pause
    exit /b 1
)

if not exist "%RPG_FLUX_PYTHON%" (
    echo Creating conda environment: %RPG_FLUX_ENV%
    "%CONDA_EXE%" create -n %RPG_FLUX_ENV% python=3.11 -y
    if errorlevel 1 (
        echo ERROR: Failed to create %RPG_FLUX_ENV%
        pause
        exit /b 1
    )
)

if not exist "%RPG_TTS_PYTHON%" (
    echo Creating conda environment: %RPG_TTS_ENV%
    "%CONDA_EXE%" create -n %RPG_TTS_ENV% python=3.11 -y
    if errorlevel 1 (
        echo ERROR: Failed to create %RPG_TTS_ENV%
        pause
        exit /b 1
    )
)

if not exist "%RPG_STT_PYTHON%" (
    echo Creating conda environment: %RPG_STT_ENV%
    "%CONDA_EXE%" create -n %RPG_STT_ENV% python=3.11 -y
    if errorlevel 1 (
        echo ERROR: Failed to create %RPG_STT_ENV%
        pause
        exit /b 1
    )
)

if not exist "src\services\image\image.lock.txt" (
    echo ERROR: Hashed image runtime lock not found
    echo Expected: src\services\image\image.lock.txt
    pause
    exit /b 1
)

if not exist "src\services\tts\tts.lock.txt" (
    echo ERROR: Hashed TTS runtime lock not found
    echo Expected: src\services\tts\tts.lock.txt
    pause
    exit /b 1
)

if not exist "src\services\stt\stt.lock.txt" (
    echo ERROR: Hashed STT runtime lock not found
    echo Expected: src\services\stt\stt.lock.txt
    pause
    exit /b 1
)

echo.
echo [ENV CHECK] FLUX
"%RPG_FLUX_PYTHON%" -c "import sys; print('FLUX Python:', sys.executable); assert sys.version_info[:2] == (3, 11), sys.version"
if errorlevel 1 (
    echo ERROR: Failed to verify %RPG_FLUX_ENV%
    pause
    exit /b 1
)

echo.
echo [ENV CHECK] STT
"%RPG_STT_PYTHON%" -c "import sys; print('STT Python:', sys.executable); assert sys.version_info[:2] == (3, 11), sys.version"
if errorlevel 1 (
    echo ERROR: Failed to verify %RPG_STT_ENV%
    pause
    exit /b 1
)

echo.
echo =============================================
echo Installing main app + FLUX into %RPG_FLUX_ENV%
echo =============================================

if not exist "src\app\providers\vendor\faster_qwen3_tts\__init__.py" (
    echo ERROR: Vendored faster_qwen3_tts package not found
    echo Expected:
    echo   src\app\providers\vendor\faster_qwen3_tts\__init__.py
    pause
    exit /b 1
)

if not exist "src\app\providers\vendor\qwen_tts\__init__.py" (
    echo ERROR: Vendored qwen_tts package not found
    echo Expected:
    echo   src\app\providers\vendor\qwen_tts\__init__.py
    pause
    exit /b 1
)

echo [1/10][FLUX] Checking pip...
"%RPG_FLUX_PYTHON%" -m pip --version

echo.
echo [2/10][FLUX] Removing conflicting torch packages...
"%RPG_FLUX_PYTHON%" -m pip uninstall -y torch torchvision torchaudio
"%RPG_FLUX_PYTHON%" -m pip uninstall -y torchtext torchdata

echo.
echo [3/10][FLUX] Installing the hashed image runtime lock...
"%RPG_FLUX_PYTHON%" -m pip install --no-cache-dir --force-reinstall --require-hashes -r src\services\image\image.lock.txt
if errorlevel 1 (
    echo ERROR: Failed to install the locked image runtime into %RPG_FLUX_ENV%
    goto :error
)

echo.
echo [ENV CHECK] TTS
"%RPG_TTS_PYTHON%" -c "import sys; print('TTS Python:', sys.executable); assert sys.version_info[:2] == (3, 11), sys.version"
if errorlevel 1 (
    echo ERROR: %RPG_TTS_ENV% must use Python 3.11
    pause
    exit /b 1
)

echo.
echo [FLUX] Cleaning conflicting pip-installed TTS packages...

REM These packages conflict with the vendored Qwen3-TTS runtime and can
REM force incompatible transformers/accelerate versions into the env.
REM We explicitly remove them to guarantee a clean deterministic runtime.

"%RPG_FLUX_PYTHON%" -m pip uninstall -y faster-qwen3-tts >nul 2>nul
if errorlevel 0 (
    echo   removed faster-qwen3-tts
) else (
    echo   faster-qwen3-tts not present
)

"%RPG_FLUX_PYTHON%" -m pip uninstall -y qwen-tts >nul 2>nul
if errorlevel 0 (
    echo   removed qwen-tts
) else (
    echo   qwen-tts not present
)

REM Optional: clear HF cache metadata for these packages (safe no-op if not present)
REM Uncomment if you see persistent version bleed-through issues
REM rmdir /s /q "%USERPROFILE%\.cache\huggingface\modules\transformers_modules" 2>nul

echo [FLUX] Cleanup complete.

echo.
echo [4/10][FLUX] Gateway requirements are included in src\services\image\image.lock.txt.


echo.
echo [5/10][FLUX] FLUX requirements are included in src\services\image\image.lock.txt.

echo.
echo [6/10][FLUX] TTS moved to dedicated %RPG_TTS_ENV% environment

echo.
echo [7/10][FLUX] Runtime dependency pins are managed by src\services\image\image.in and its hashed lock.

echo.
echo [8/10][FLUX] Downloading default LLM (Qwen3-4B Q8_0)...
if not exist "%OMNIX_LLM_MODELS_DIR%" mkdir "%OMNIX_LLM_MODELS_DIR%"
"%RPG_FLUX_PYTHON%" -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='qwen/Qwen3-4B-Instruct-2507-GGUF', filename='qwen3-4b-instruct-2507-q8_0.gguf', local_dir=r'%OMNIX_LLM_MODELS_DIR%', local_dir_use_symlinks=False)" 2>nul
if errorlevel 1 (
    echo WARNING: Could not auto-download Qwen3-4B GGUF model
) else (
    echo Qwen3-4B model downloaded to %OMNIX_LLM_MODELS_DIR%/
)

echo.
echo [9/10][FLUX] Downloading the Memory v2 embedding model (multilingual-e5-small)...
set "PYTHONPATH=%CD%\src"
"%RPG_FLUX_PYTHON%" -m app.platform.assistant_memory.v2.embeddings download
if errorlevel 1 (
    echo WARNING: Could not download the Memory v2 embedding model. Memory retrieval will match words only.
    echo          Retry later with: "%RPG_FLUX_PYTHON%" -m app.platform.assistant_memory.v2.embeddings download
)

echo.
echo [10/10][FLUX] Verifying main app runtime...
set PYTHONPATH=%CD%\src
"%RPG_FLUX_PYTHON%" -c "import torch, torchvision, torchaudio; print('torch:', torch.__version__); print('torchvision:', torchvision.__version__); print('torchaudio:', torchaudio.__version__)"
"%RPG_FLUX_PYTHON%" -c "import torch; print('torch:', torch.__version__)"
if errorlevel 1 goto :error
"%RPG_FLUX_PYTHON%" -c "import torchvision; print('torchvision:', torchvision.__version__)"
if errorlevel 1 goto :error
"%RPG_FLUX_PYTHON%" -c "import diffusers; print('diffusers OK')"
if errorlevel 1 goto :error
"%RPG_FLUX_PYTHON%" -c "from app.platform.image.flux_pipeline_loading import validate_flux_pipeline_import; s=validate_flux_pipeline_import(); print('FLUX:', 'READY' if s.get('ok') else 'NOT READY', s.get('error','')); raise SystemExit(0 if s.get('ok') else 1)"
if errorlevel 1 goto :error
echo [FLUX] Runtime verification complete.
echo =============================================
echo FLUX: READY
echo =============================================

echo.
echo =============================================
echo Installing dedicated TTS service into %RPG_TTS_ENV%
echo =============================================

echo.
echo [1/7][TTS] Checking pip...
"%RPG_TTS_PYTHON%" -m pip --version
if errorlevel 1 goto :error

echo.
echo [2/7][TTS] Removing conflicting torch packages...
"%RPG_TTS_PYTHON%" -m pip uninstall -y torch torchvision torchaudio
"%RPG_TTS_PYTHON%" -m pip uninstall -y torchtext torchdata

echo.
echo [3/7][TTS] Installing the hashed TTS runtime lock...
"%RPG_TTS_PYTHON%" -m pip install --no-cache-dir --force-reinstall --require-hashes -r src\services\tts\tts.lock.txt
if errorlevel 1 (
    echo ERROR: Failed to install the locked TTS runtime into %RPG_TTS_ENV%
    goto :error
)

echo.
echo [4/7][TTS] Verifying torch CUDA build...
"%RPG_TTS_PYTHON%" -c "import torch, torchaudio; print('torch:', torch.__version__); print('torchaudio:', torchaudio.__version__); print('torch_cuda:', torch.version.cuda); print('cuda_available:', torch.cuda.is_available())"
if errorlevel 1 goto :error

echo.
echo [5/7][TTS] TTS requirements and torch pins are included in src\services\tts\tts.lock.txt.

echo.
echo =============================================
echo Downloading Qwen3-TTS model
echo =============================================

call "%OMNIX_REPO_ROOT%\scripts\requirements\download_tts_only.bat"
if errorlevel 1 goto :error

echo.
echo [6/7][TTS] Checking local Qwen3-TTS files...
"%RPG_TTS_PYTHON%" -c "from pathlib import Path; p=Path(r'%OMNIX_QWEN3_TTS_MODEL_DIR%'); shards=list(p.glob('*.safetensors')); print('model_dir:', p); print('safetensors_shards:', [s.name for s in shards]); assert (p/'config.json').exists(), 'Missing config.json'; assert (p/'preprocessor_config.json').exists(), 'Missing preprocessor_config.json'; assert shards, 'No safetensors shards found'"
if errorlevel 1 goto :error

echo.
echo [7/7][TTS] Attempting real local from_pretrained load...
"%RPG_TTS_PYTHON%" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from app.providers.vendor.qwen_tts.inference.qwen3_tts_model import Qwen3TTSModel; model_dir=r'%OMNIX_QWEN3_TTS_MODEL_DIR%'; print('Loading from:', model_dir); model = Qwen3TTSModel.from_pretrained(model_dir); print('Qwen3TTSModel local load OK:', type(model).__name__)"
if errorlevel 1 goto :error

echo.
echo [VERIFY][TTS] transformers/tokenizers/onnxruntime versions.
"%RPG_TTS_PYTHON%" -c "import transformers, tokenizers, onnxruntime; print('transformers:', transformers.__version__); print('tokenizers:', tokenizers.__version__); print('onnxruntime:', onnxruntime.__version__)"
if errorlevel 1 goto :error

echo.
echo [POST-CHECK][TTS] Verifying tts_server import...
"%RPG_TTS_PYTHON%" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.tts import tts_server; print('tts_server import OK')"
if errorlevel 1 goto :error

echo.
echo [POST-CHECK][TTS] Verifying HTTP TTS contract boot path...
"%RPG_TTS_PYTHON%" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.tts import tts_server; app = tts_server.app; print('tts_server app OK')"
if errorlevel 1 goto :error

echo.
echo [POST-CHECK][TTS] Verifying provider status helper...
"%RPG_TTS_PYTHON%" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.tts import tts_server; s = tts_server.get_tts_service_status(); print('TTS:', 'READY' if s.get('ok') else 'NOT READY', s.get('error',''))"
if errorlevel 1 goto :error

echo [TTS] Runtime verification complete.

echo.
echo =============================================
echo Installing Parakeet STT into %RPG_STT_ENV%
echo =============================================

echo [1/7][STT] Checking pip...
"%RPG_STT_PYTHON%" -m pip --version
if errorlevel 1 (
    echo ERROR: Failed to upgrade pip tools in %RPG_STT_ENV%
    pause
    exit /b 1
)

echo.
echo [2/7][STT] Removing conflicting torch packages...
"%RPG_STT_PYTHON%" -m pip uninstall -y torch torchvision torchaudio

echo.
echo [3/7][STT] Installing the hashed STT runtime lock...
"%RPG_STT_PYTHON%" -m pip install --no-cache-dir --force-reinstall --require-hashes -r src\services\stt\stt.lock.txt
if errorlevel 1 (
    echo ERROR: Failed to install the locked STT runtime into %RPG_STT_ENV%
    goto :error
)

echo.
echo [5/7][STT] Torch and Transformers pins are included in src\services\stt\stt.lock.txt.

echo.
echo [7/7][STT] Pre-downloading Parakeet model...
if not exist "%OMNIX_STT_MODELS_DIR%" mkdir "%OMNIX_STT_MODELS_DIR%"
"%RPG_STT_PYTHON%" -c "import os; os.environ['NEMO_CACHE_DIR'] = r'%OMNIX_STT_MODELS_DIR%'; from nemo.collections.asr.models import ASRModel; ASRModel.from_pretrained('nvidia/parakeet-tdt-0.6b-v2'); print('Parakeet model downloaded successfully!')" 2>nul
if errorlevel 1 (
    echo WARNING: Failed to pre-download Parakeet model
    echo It will be downloaded on first use instead
)

echo.
echo [VERIFY][STT] Verifying STT runtime...
"%RPG_STT_PYTHON%" -c "import torch, torchvision, torchaudio; print('torch:', torch.__version__); print('torchvision:', torchvision.__version__); print('torchaudio:', torchaudio.__version__)"
"%RPG_STT_PYTHON%" -c "import nemo.collections.asr as nemo_asr; print('NeMo ASR: OK')"
if errorlevel 1 (
    echo ERROR: Verification failed for %RPG_STT_ENV%
    pause
    exit /b 1
)

echo.
echo =============================================
echo Installing Hermes Agent sidecar
echo =============================================
if /I "%OMNIX_SKIP_HERMES_SETUP%"=="1" (
    echo Skipping Hermes setup because OMNIX_SKIP_HERMES_SETUP=1.
) else if exist "%OMNIX_REPO_ROOT%\scripts\setup_hermes.ps1" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%OMNIX_REPO_ROOT%\scripts\setup_hermes.ps1"
    if errorlevel 1 goto :error
) else (
    echo ERROR: scripts\setup_hermes.ps1 not found
    goto :error
)

echo.
echo =============================================
echo Installing governed browser and MCP tools
echo =============================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%OMNIX_REPO_ROOT%\scripts\setup_agent_tools.ps1"
if errorlevel 1 (
    echo ERROR: Governed browser/MCP tool setup failed
    goto :error
)

echo.
echo =============================================
echo Live portrait ^(optional^)
echo =============================================
REM FLOAT's talking portrait for live calls (docs\architecture\OMNIX_LIVE_PORTRAIT_ROADMAP.md). Its models are
REM installed from Settings, Models; this only builds its environment, and only when asked.
if /I not "%OMNIX_SETUP_PORTRAIT%"=="1" (
    echo Skipping: set OMNIX_SETUP_PORTRAIT=1 to build the omnix-portrait environment.
) else (
    if not exist "%CONDA_ROOT%\envs\omnix-portrait\python.exe" "%CONDA_EXE%" create -n omnix-portrait python=3.11 -y
    "%CONDA_ROOT%\envs\omnix-portrait\python.exe" -m pip install --no-cache-dir --require-hashes -r src\services\portrait\portrait.lock.txt
    if errorlevel 1 goto :error
    "%CONDA_ROOT%\envs\omnix-portrait\python.exe" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.portrait import portrait_server; print('portrait_server app OK')"
    if errorlevel 1 goto :error
)

echo.
echo =============================================
echo Music Studio ^(optional^)
echo =============================================
REM ACE-Step 1.5's environment (docs\architecture\OMNIX_MUSIC_STUDIO_ROADMAP.md). Its models are installed from
REM Settings, Models; this only builds its environment, and only when asked.
if /I not "%OMNIX_SETUP_MUSIC%"=="1" (
    echo Skipping: set OMNIX_SETUP_MUSIC=1 to build the omnix-music environment.
) else (
    if not exist "%CONDA_ROOT%\envs\omnix-music\python.exe" "%CONDA_EXE%" create -n omnix-music python=3.11 -y
    "%CONDA_ROOT%\envs\omnix-music\python.exe" -m pip install --no-cache-dir --require-hashes -r src\services\music\music.lock.txt
    if errorlevel 1 goto :error
    "%CONDA_ROOT%\envs\omnix-music\python.exe" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.music import music_server; print('music_server app OK')"
    if errorlevel 1 goto :error
)
REM ACE Music v1 Flash, a second engine, runs in an environment of its own. Read its licence first (docs\SETUP.md).
if /I "%OMNIX_SETUP_MUSIC_FLASH%"=="1" (
    if not exist "%CONDA_ROOT%\envs\omnix-music-flash\python.exe" "%CONDA_EXE%" create -n omnix-music-flash python=3.13 -y
    "%CONDA_ROOT%\envs\omnix-music-flash\python.exe" -m pip install --no-cache-dir --require-hashes -r src\services\music\flash.lock.txt
    if errorlevel 1 goto :error
    "%CONDA_ROOT%\envs\omnix-music-flash\python.exe" -c "import sys; sys.path.insert(0, r'%OMNIX_REPO_ROOT%\src'); from services.music import ace_music_engine, engine_child; print('music engine process OK')"
    if errorlevel 1 goto :error
)

echo.
echo [PostgreSQL] Local database ^(docker-compose.postgres.yml^)
if not defined OMNIX_POSTGRES_PORT set "OMNIX_POSTGRES_PORT=5432"
"%RPG_FLUX_PYTHON%" -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(0 if s.connect_ex(('127.0.0.1', %OMNIX_POSTGRES_PORT%)) == 0 else 1)"
if not errorlevel 1 (
    echo PostgreSQL is already listening on 127.0.0.1:%OMNIX_POSTGRES_PORT%; leaving it as it is.
) else (
    REM Only a machine without a database gets one; an existing install is never touched.
    where docker >nul 2>nul
    if errorlevel 1 (
        echo WARNING: Docker not found and nothing listens on %OMNIX_POSTGRES_PORT%; install PostgreSQL 17 ^(docs\SETUP.md^).
    ) else (
        docker compose -f "%OMNIX_REPO_ROOT%\docker-compose.postgres.yml" up -d --wait
        if errorlevel 1 (
            echo WARNING: Could not start PostgreSQL with Docker; see docs\SETUP.md.
        ) else (
            echo PostgreSQL started. Configure OMNIX_DATABASE_URL and apply migrations ^(docs\SETUP.md^).
        )
    )
)

echo.
echo =============================================
echo Setup Complete!
echo =============================================
echo.
echo Environments:
echo   - %RPG_FLUX_ENV% : main app + FLUX
echo   - %RPG_TTS_ENV%  : vendored Qwen3-TTS
echo   - %RPG_STT_ENV%  : Parakeet STT only
echo   - Hermes Agent sidecar : installed/configured via scripts\setup_hermes.ps1
echo   - agent-browser + MCPorter : installed/configured via scripts\setup_agent_tools.ps1
echo.
echo Python interpreters:
echo   - %RPG_FLUX_PYTHON%
echo   - %RPG_TTS_PYTHON%
echo   - %RPG_STT_PYTHON%
echo.
echo IMPORTANT:
echo   - Do not rely on bare python or pip
echo   - Do not rely on project venv for FLUX/TTS/STT services
echo   - start_all.bat must use exact interpreter paths
echo.
pause
endlocal
exit /b 0

:error
echo.
echo =============================================
echo SETUP FAILED
echo =============================================
pause
exit /b 1
