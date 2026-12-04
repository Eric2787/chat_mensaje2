"""Technology-neutral application ports."""
from abc import ABC,abstractmethod
from datetime import datetime
from uuid import UUID
class PasswordHasher(ABC):
 @abstractmethod
 def hash(self,password:str)->str: raise NotImplementedError
 @abstractmethod
 def verify(self,hashed:str,password:str)->bool: raise NotImplementedError
 @abstractmethod
 def needs_rehash(self,hashed:str)->bool: raise NotImplementedError
class TokenService(ABC):
 @abstractmethod
 def issue_access(self,user_id:UUID,session_id:UUID,roles:list[str],now:datetime)->tuple[str,int]: raise NotImplementedError
 @abstractmethod
 def decode_access(self,token:str)->dict: raise NotImplementedError
 @abstractmethod
 def new_refresh(self,session_id:UUID)->tuple[str,str,UUID]: raise NotImplementedError
 @abstractmethod
 def hash_refresh(self,token:str)->str: raise NotImplementedError
 @abstractmethod
 def jwks(self)->dict: raise NotImplementedError
class Clock(ABC):
 @abstractmethod
 def now(self)->datetime: raise NotImplementedError
