"""
Memory layer: Persist and retrieve user preferences and session artifacts.
"""

import json
import os
from typing import Optional, List
from datetime import datetime
from .schemas.io_models import UserPreferences, SolveResult


class MemoryLayer:
    """Handles persistence of user preferences and session history."""
    
    def __init__(self, memory_file: str = "agent/memory.json"):
        self.memory_file = memory_file
        self._ensure_memory_file()
    
    def _ensure_memory_file(self):
        """Ensure memory file exists with proper structure."""
        if not os.path.exists(self.memory_file):
            os.makedirs(os.path.dirname(self.memory_file), exist_ok=True)
            with open(self.memory_file, 'w') as f:
                json.dump({
                    "preferences": None,
                    "session_history": [],
                    "last_problem": None,
                    "last_result": None
                }, f, indent=2)
    
    def save_preferences(self, preferences: UserPreferences) -> None:
        """Save user preferences to memory."""
        memory_data = self._load_memory()
        
        # Check for duplicates
        existing_prefs = memory_data.get("preferences")
        if existing_prefs and self._preferences_equal(existing_prefs, preferences.dict()):
            return  # No need to save duplicates
        
        memory_data["preferences"] = preferences.dict()
        self._save_memory(memory_data)
    
    def get_preferences(self) -> Optional[UserPreferences]:
        """Retrieve user preferences from memory."""
        memory_data = self._load_memory()
        prefs_data = memory_data.get("preferences")
        
        if not prefs_data:
            return None
        
        return UserPreferences(**prefs_data)
    
    def merge_preferences(self, new_preferences: UserPreferences) -> UserPreferences:
        """Merge new preferences with existing ones."""
        existing = self.get_preferences()
        
        if not existing:
            self.save_preferences(new_preferences)
            return new_preferences
        
        # Merge non-None values
        merged_data = existing.dict()
        new_data = new_preferences.dict()
        
        for key, value in new_data.items():
            if value is not None:
                merged_data[key] = value
        
        merged_prefs = UserPreferences(**merged_data)
        self.save_preferences(merged_prefs)
        return merged_prefs
    
    def append_result(self, result: SolveResult) -> None:
        """Append a solve result to session history."""
        memory_data = self._load_memory()
        
        result_entry = {
            "timestamp": datetime.now().isoformat(),
            "result": result.dict()
        }
        
        memory_data["session_history"].append(result_entry)
        memory_data["last_result"] = result.dict()
        self._save_memory(memory_data)
    
    def get_last_problem(self) -> Optional[dict]:
        """Get the last problem that was processed."""
        memory_data = self._load_memory()
        return memory_data.get("last_problem")
    
    def get_last_result(self) -> Optional[SolveResult]:
        """Get the last solve result."""
        memory_data = self._load_memory()
        last_result_data = memory_data.get("last_result")
        
        if not last_result_data:
            return None
        
        return SolveResult(**last_result_data)
    
    def get_session_history(self, limit: int = 10) -> List[dict]:
        """Get recent session history."""
        memory_data = self._load_memory()
        history = memory_data.get("session_history", [])
        return history[-limit:] if limit else history
    
    def clear_session(self) -> None:
        """Clear session history but keep preferences."""
        memory_data = self._load_memory()
        memory_data["session_history"] = []
        memory_data["last_problem"] = None
        memory_data["last_result"] = None
        self._save_memory(memory_data)
    
    def _load_memory(self) -> dict:
        """Load memory data from file."""
        try:
            with open(self.memory_file, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {
                "preferences": None,
                "session_history": [],
                "last_problem": None,
                "last_result": None
            }
    
    def _save_memory(self, memory_data: dict) -> None:
        """Save memory data to file."""
        with open(self.memory_file, 'w') as f:
            json.dump(memory_data, f, indent=2)
    
    def _preferences_equal(self, prefs1: dict, prefs2: dict) -> bool:
        """Check if two preference dictionaries are equal."""
        # Compare all fields except None values
        for key in prefs1:
            if prefs1[key] is not None and prefs2.get(key) is not None:
                if prefs1[key] != prefs2[key]:
                    return False
        return True
