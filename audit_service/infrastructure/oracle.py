import oracledb
from config.settings import Settings
class OraclePool:
    def __init__(self,settings:Settings): self.settings=settings; self.pool=None
    async def open(self):
        self.pool=oracledb.create_pool_async(user=self.settings.db_user,password=self.settings.db_password.get_secret_value(),
            dsn=self.settings.db_dsn,min=self.settings.pool_min,max=self.settings.pool_max,increment=self.settings.pool_increment)
    async def close(self):
        if self.pool: await self.pool.close(force=True); self.pool=None
