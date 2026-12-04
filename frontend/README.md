# NetPulse dashboard

The React and TypeScript dashboard loads the device inventory from the FastAPI
backend at `/devices`. During development, Vite proxies that request to
`http://127.0.0.1:8000`.

Run the API from the repository root, then start the dashboard:

```bash
npm install
npm run build
npm run dev
```
