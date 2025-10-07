Rendezvous Server (FastAPI)

Run locally:

1. Create/activate a virtual env.
2. Install deps from this folder:

   pip install -e .

3. Start the server:

   python -m server.main

It listens on 0.0.0.0:8000

Endpoints:
- GET / -> health
- POST /register/{username}
- GET /users

