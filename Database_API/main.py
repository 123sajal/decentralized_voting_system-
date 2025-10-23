  # Import required modules
import dotenv
import os
import mysql.connector
from fastapi import FastAPI, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from mysql.connector import errorcode
import jwt

# Loading the environment variables
dotenv.load_dotenv()

# Initialize the todoapi app
app = FastAPI()

# Define the allowed origins for CORS
origins = [
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connect to the MySQL database
try:
    cnx = mysql.connector.connect(
        user=os.environ['MYSQL_USER'],
        password=os.environ['MYSQL_PASSWORD'],
        host=os.environ['MYSQL_HOST'],
        database=os.environ['MYSQL_DB'],
    )
    cursor = cnx.cursor()
except mysql.connector.Error as err:
    if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
        print("Something is wrong with your user name or password")
    elif err.errno == errorcode.ER_BAD_DB_ERROR:
        print("Database does not exist")
    else:
        print(err)

# Define the authentication middleware
async def authenticate(request: Request):
    try:
        api_key = request.headers.get('authorization').replace("Bearer ", "")
        cursor.execute("SELECT * FROM voters WHERE voter_id = %s", (api_key,))
        if api_key not in [row[0] for row in cursor.fetchall()]:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Forbidden"
            )
    except:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Forbidden"
        )

# Define the POST endpoint for login
@app.get("/login")
async def login(request: Request, voter_id: str, password: str):
    role = await get_role(voter_id, password)

    # Assuming authentication is successful, generate a token
    token = jwt.encode({'password': password, 'voter_id': voter_id, 'role': role}, os.environ['SECRET_KEY'], algorithm='HS256')

    return {'token': token, 'role': role}

# Define the POST endpoint for adding users (admin only)
@app.post("/add-user")
async def add_user(request: Request):
    try:
        # Parse JSON request body
        body = await request.json()
        voter_id = body.get('voter_id')
        password = body.get('password')
        role = body.get('role', 'user')
        
        print(f"Attempting to add user: voter_id='{voter_id}', role='{role}'")
        
        if not voter_id or not password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="voter_id and password are required"
            )
        
        # Check if user already exists
        cursor.execute("SELECT * FROM voters WHERE voter_id = %s", (voter_id,))
        existing_user = cursor.fetchone()
        print(f"Existing user check result: {existing_user}")
        
        if existing_user:
            print("User already exists in database")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already exists"
            )
        
        # Validate role
        if role not in ['admin', 'user']:
            role = 'user'  # Default to user if invalid role
        
        # Insert new user
        print(f"Inserting new user into database...")
        cursor.execute("INSERT INTO voters (voter_id, role, password) VALUES (%s, %s, %s)", 
                      (voter_id, role, password))
        cnx.commit()
        print(f"User added successfully to database")
        
        return {'message': 'User added successfully', 'voter_id': voter_id, 'role': role}
        
    except mysql.connector.Error as err:
        print(f"Database error: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )
    except Exception as e:
        print(f"Error adding user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add user"
        )

# Replace 'admin' with the actual role based on authentication
async def get_role(voter_id, password):
    try:
        print(f"Checking login for voter_id: '{voter_id}', password: '{password}'")
        cursor.execute("SELECT role FROM voters WHERE voter_id = %s AND password = %s", (voter_id, password,))
        role = cursor.fetchone()
        print(f"Database result: {role}")
        if role:
            return role[0]
        else:
            print("No matching user found in database")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid voter id or password"
            )
    except mysql.connector.Error as err:
        print(f"Database error: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )
