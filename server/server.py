import time
from fastapi import FastAPI, Request
from pydantic import BaseModel

# 1. FastAPI app ka instance banayein
app = FastAPI()

# Yeh ek simple in-memory "database" hai online users ko store karne ke liye.
# Jab server restart hoga, yeh data chala jayega.
# Key: username, Value: user ki saari details
online_users = {}

# 2. User se aane wale data ka structure (model) define karein
class User(BaseModel):
    display_name: str
    port: int
    tags: str = ""

# 3. Server ke main URLs (endpoints) banayein

@app.get("/")
def read_root():
    """Server chal raha hai ya nahi, yeh check karne ke liye ek simple URL."""
    return {"status": "Rendezvous server is running"}

@app.post("/register/{username}")
def register_user(username: str, user: User, request: Request):
    """
    Jab user online aata hai, to woh is URL ko call karke register karta hai.
    Server user ki info aur uska Public IP address store kar leta hai.
    """
    # User ka public IP address request se mil jaata hai
    client_ip = request.client.host

    user_data = user.dict()
    user_data['ip'] = client_ip
    user_data['last_seen'] = time.time()  # Abhi ka time record karein

    online_users[username] = user_data
    
    print(f"Registered/Updated user: {username} at IP {client_ip}")
    return {"status": "success", "username": username, "ip": client_ip}


@app.get("/users")
def get_online_users():
    """
    Sabhi online users ki list deta hai.
    Yeh un users ko filter kar deta hai jo 60 seconds se zyaada inactive hain.
    """
    current_time = time.time()
    active_users = {}
    
    for username, data in online_users.items():
        # User ko offline maanein agar 60 sec se koi update nahi hai
        if current_time - data.get('last_seen', 0) < 60:
            active_users[username] = data
            
    return active_users

