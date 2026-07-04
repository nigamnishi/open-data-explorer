"""
Configuration utilities for Open Data Explorer.
Loads environment variables and provides global config access.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_kaggle_credentials():
    """
    Retrieves Kaggle credentials from the environment.
    Returns:
        tuple: (KAGGLE_USERNAME, KAGGLE_KEY)
    """
    username = os.environ.get("KAGGLE_USERNAME")
    key = os.environ.get("KAGGLE_KEY")
    return username, key
