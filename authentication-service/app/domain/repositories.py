"""Repository contracts owned by the domain."""
from __future__ import annotations
from abc import ABC, abstractmethod
from uuid import UUID
from .models import User, Session, AuthEvent
class UserRepository(ABC):
 @abstractmethod
 def get_by_id(self,user_id:UUID)->User|None: raise NotImplementedError
 @abstractmethod
 def get_by_identifier(self,value:str)->User|None: raise NotImplementedError
 @abstractmethod
 def add(self,user:User)->None: raise NotImplementedError
 @abstractmethod
 def save(self,user:User)->None: raise NotImplementedError
 @abstractmethod
 def list(self,offset:int,limit:int)->tuple[list[User],int]: raise NotImplementedError
class SessionRepository(ABC):
 @abstractmethod
 def add(self,s:Session)->None: raise NotImplementedError
 @abstractmethod
 def get(self,sid:UUID)->Session|None: raise NotImplementedError
 @abstractmethod
 def find_by_refresh_jti(self,jti:UUID)->Session|None: raise NotImplementedError
 @abstractmethod
 def save(self,s:Session)->None: raise NotImplementedError
 @abstractmethod
 def list_for_user(self,uid:UUID)->list[Session]: raise NotImplementedError
 @abstractmethod
 def revoke_all(self,uid:UUID,at)->int: raise NotImplementedError
 @abstractmethod
 def revoke_family(self,fid:UUID,at)->int: raise NotImplementedError
class EventRepository(ABC):
 @abstractmethod
 def add(self,e:AuthEvent)->None: raise NotImplementedError
 @abstractmethod
 def list(self,offset:int,limit:int)->tuple[list[AuthEvent],int]: raise NotImplementedError
class UnitOfWork(ABC):
 users:UserRepository; sessions:SessionRepository; events:EventRepository
 @abstractmethod
 def __enter__(self): raise NotImplementedError
 @abstractmethod
 def __exit__(self,*args): raise NotImplementedError
 @abstractmethod
 def commit(self)->None: raise NotImplementedError
 @abstractmethod
 def rollback(self)->None: raise NotImplementedError
