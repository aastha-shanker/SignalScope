
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  if (command === "build" && !env.VITE_API_BASE_URL?.trim()) {
    throw new Error("VITE_API_BASE_URL must be configured for a production build.");
  }

  return {
    plugins: [
      react(),
      tailwindcss(),
    ],
  };
})
