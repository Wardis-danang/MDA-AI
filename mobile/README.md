# MDA FabricCare Mobile

The Expo / React Native client uses the same local FastAPI server and SQLite wardrobe
as the web app. All photos and API requests go to your configured server, not the old
remote project.

1. Start the backend in the parent folder using your existing training environment.
   For physical phone testing only, bind to the LAN:
   `..\backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`.
2. Connect the phone and computer to the same trusted Wi-Fi. Run `ipconfig` on Windows
   to find the computer's IPv4 address. Allow port 8000 only on a trusted private network.
3. In this folder copy .env.example to .env.local and set the actual LAN IPv4.
   Android emulator can use http://10.0.2.2:8000; iOS simulator can use localhost.
4. With Node 22.13+ (the existing project's Expo SDK 58), run `npm install`,
   `npx expo install --fix`, `npm run typecheck`, then `npx expo start`.
   Scan the QR with a matching Expo Go app. Native devices / network HTTP policy can
   require a trusted HTTPS development endpoint or native development build.
5. Take a label photo or choose one, scan, verify each symbol, save and open Wash Planner.

Expo package installation, physical camera and device networking have not been verified
in the development environment. Start with the web app, then test mobile.
The backend has no accounts or multi-user isolation. Do not expose it to the public internet.
