These files are the source of `../flow.bundle.js` and `../scene.bundle.js`. You need them only to change the 3D views:

```bash
npm install three esbuild
npx esbuild flow.js --bundle --minify --format=iife --outfile=../flow.bundle.js
npx esbuild scene.js --bundle --minify --format=iife --outfile=../scene.bundle.js
```
