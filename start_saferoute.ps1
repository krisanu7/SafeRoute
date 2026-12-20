# Launch SafeRoute AI FastAPI Backend and React Vite Frontend
Start-Process -FilePath "d:\SafeRouteAi\venv\Scripts\uvicorn.exe" -ArgumentList "backend.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "d:\SafeRouteAi"
Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory "d:\SafeRouteAi\frontend"
Write-Host "SafeRoute AI started:"
Write-Host "  Backend API : http://127.0.0.1:8000/docs"
Write-Host "  Frontend UI : http://127.0.0.1:5173"
