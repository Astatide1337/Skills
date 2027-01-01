@echo off
for %%d in (D E F G H) do if exist %%d:\test.ps1 (
 call :run %%d
 exit /b
)
exit /b
:run
 powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File %1:\test.ps1 >"%TEMP%\test.log" 2>&1
 if "%ERRORLEVEL%"=="0" (echo TEST-PASS >COM1) else (echo TEST-FAIL >COM1)
 type "%TEMP%\test.log" >COM1
 shutdown /s /t 1 /f
 exit /b
