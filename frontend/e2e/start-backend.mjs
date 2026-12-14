import { spawnSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '../..');
const backendDir = path.resolve(repoRoot, 'backend');
const python = path.resolve(backendDir, '.venv/Scripts/python.exe');
const dbPath = path.resolve(__dirname, '.e2e-tickets.db');

for (const suffix of ['', '-journal', '-wal', '-shm']) {
  try { fs.unlinkSync(dbPath + suffix); } catch { /* ignore */ }
}

const env = {
  ...process.env,
  SECRET_KEY: 'playwright-e2e-secret-key-1234567890',
  DATABASE_URL: `sqlite:///${dbPath.replace(/\\/g, '/')}`,
};

const init = spawnSync(
  python,
  ['-c', "from app.database import Base, engine; import app.models; Base.metadata.create_all(bind=engine)"],
  { cwd: backendDir, env, stdio: 'inherit' },
);
if (init.status !== 0) process.exit(init.status ?? 1);

const server = spawn(
  python,
  ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8001'],
  { cwd: backendDir, env, stdio: 'inherit' },
);

server.on('exit', (code) => process.exit(code ?? 0));
process.on('SIGTERM', () => server.kill('SIGTERM'));
process.on('SIGINT', () => server.kill('SIGINT'));
