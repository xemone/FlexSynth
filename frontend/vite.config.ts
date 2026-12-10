import { defineConfig } from "vite";

// Builds the viewport into the Python package, so `pip install` ships it and the owner never needs Node.
export default defineConfig({
  base: "./",
  build: {
    outDir: "../flexsynth/web/dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1500,
    sourcemap: false,
  },
});
