from .server import app


if __name__ == "__main__":
    import uvicorn
    # Run the rendezvous server
    uvicorn.run(app, host="0.0.0.0", port=8000)
