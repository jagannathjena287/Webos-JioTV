@echo off
echo ==============================================
echo Building JioTV for LG webOS (.ipk package)...
echo ==============================================
call npm run build
if %ERRORLEVEL% equ 0 (
    echo [SUCCESS] Package created in .\dist\
) else (
    echo [ERROR] Build failed.
    exit /b 1
)
