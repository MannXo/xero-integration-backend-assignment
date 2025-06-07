from fastapi import HTTPException, Cookie, status
from typing import Optional, Dict, Any
from .session import session_store

async def get_session(session_id: Optional[str] = Cookie(None)) -> Dict[str, Any]:
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No session found"
        )
    
    session_data = session_store.get_session(session_id)
    if not session_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session"
        )
    
    return session_data

async def get_authenticated_session(session_data: Dict = Depends(get_session)) -> Dict[str, Any]:
    if not session_data.get("xero_tokens"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Xero authentication required"
        )
    return session_data