/**
 * Capture 4 reviewer screenshots into docs/screenshots/.
 * Uses fixture/mock mode (FIXTURE_MODE=1). Starts API + Next if they are down.
 *
 *   make capture
 *   # or: cd frontend && npx tsx ../scripts/capture-screenshots.ts
 */
import { chromium } from "../frontend/node_modules/@playwright/test";
import { spawn, type ChildProcess } from "child_process";
import fs from "fs";
import path from "path";

const REPO = path.resolve(__dirname, "..");
const OUT = path.join(REPO, "docs", "screenshots");
const API = "http://127.0.0.1:8000";
const WEB = "http://127.0.0.1:3000";
const PYTHON = fs.existsSync(path.join(REPO, ".venv/bin/python"))
  ? path.join(REPO, ".venv/bin/python")
  : "python3";

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

async function up(url: string, timeoutMs = 90_000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(url, { cache: "no-store" });
      if (r.ok) return true;
    } catch {
      /* not yet */
    }
    await sleep(400);
  }
  throw new Error(`Timeout waiting for ${url}`);
}

function start(cmd: string, args: string[], cwd: string, env: NodeJS.ProcessEnv): ChildProcess {
  const child = spawn(cmd, args, {
    cwd,
    env: { ...process.env, ...env },
    stdio: "inherit",
    shell: false,
  });
  return child;
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const started: ChildProcess[] = [];
  let apiUp = false;
  let webUp = false;
  try {
    apiUp = await fetch(`${API}/health`)
      .then((r) => r.ok)
      .catch(() => false);
    webUp = await fetch(WEB)
      .then((r) => r.ok)
      .catch(() => false);
  } catch {
    /* spawn below */
  }

  if (!apiUp) {
    started.push(
      start(
        PYTHON,
        ["-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
        path.join(REPO, "backend"),
        { PYTHONPATH: path.join(REPO, "backend"), FIXTURE_MODE: "1" }
      )
    );
  }
  if (!webUp) {
    started.push(
      start("npm", ["run", "dev"], path.join(REPO, "frontend"), {
        BACKEND_URL: API,
      })
    );
  }
  await up(`${API}/health`);
  await up(WEB);

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });

  await page.goto(`${WEB}/access?code=DEMO-2026`, { waitUntil: "networkidle" });
  await page.waitForURL(/\/$/);
  await page.getByTestId("landing").waitFor();
  await page.getByTestId("use-sample").click();
  await page.waitForFunction(() => {
    const el = document.querySelector('[data-testid="remarks-input"]') as HTMLTextAreaElement | null;
    return Boolean(el && el.value.length > 40);
  });
  await page.screenshot({ path: path.join(OUT, "01-input.png"), fullPage: true });

  await page.getByTestId("run-simulation").click();
  await page.waitForURL(/\/run\//, { timeout: 30_000 });
  await page.getByTestId("run-view").waitFor();
  await page.getByTestId("analyst-card").first().waitFor({ timeout: 60_000 });
  await page.screenshot({ path: path.join(OUT, "02-running.png"), fullPage: true });

  await page.getByTestId("run-status").filter({ hasText: /completed|partial/i }).waitFor({
    timeout: 60_000,
  });
  await page.screenshot({ path: path.join(OUT, "03-output.png"), fullPage: true });

  await page.goto(`${WEB}/eval/ACME/2026-07-29`, { waitUntil: "domcontentloaded" });
  await page.getByTestId("eval-report").waitFor({ timeout: 60_000 });
  await page.screenshot({ path: path.join(OUT, "04-eval.png"), fullPage: true });

  await browser.close();
  for (const child of started) {
    child.kill("SIGTERM");
  }
  console.log(`Wrote screenshots to ${OUT}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
