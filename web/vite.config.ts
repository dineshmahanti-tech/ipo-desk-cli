import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import tailwindcss from '@tailwindcss/vite';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const webRoot = dirname(fileURLToPath(import.meta.url));
const packageMetadata = JSON.parse(readFileSync(resolve(webRoot, 'package.json'), 'utf8')) as {
  name?: string;
  version?: string;
};

let buildCommit = 'dev';
try {
  buildCommit = execFileSync('git', ['rev-parse', '--short', 'HEAD'], {
    cwd: webRoot,
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'ignore']
  }).trim() || 'dev';
} catch {
  buildCommit = 'dev';
}

export default defineConfig({
  base: './',
  plugins: [tailwindcss(), svelte()],
  define: {
    'import.meta.env.WLI_APP_NAME': JSON.stringify(packageMetadata.name || ''),
    'import.meta.env.WLI_APP_VERSION': JSON.stringify(packageMetadata.version || ''),
    'import.meta.env.WLI_BUILD_COMMIT': JSON.stringify(buildCommit),
    'import.meta.env.WLI_BUILD_TIMESTAMP': JSON.stringify(new Date().toISOString())
  },
  server: {
    port: 5173,
    fs: { allow: ['..'] }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true
  }
});
