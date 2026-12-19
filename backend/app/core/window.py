"""A Redis script makes admission atomic across processes, using server time."""

from uuid import uuid4

from fastapi import HTTPException
from redis.exceptions import RedisError

# Both keys use the same Redis cluster hash slot. Purge expired reservations
# before applying a delta. A completion never revives an expired reservation.
WINDOW = """
local times, values = KEYS[1], KEYS[2]
local action, id = ARGV[1], ARGV[2]
local delta, rpm, tpm = tonumber(ARGV[3]), tonumber(ARGV[4]), tonumber(ARGV[5])
local clock = redis.call("TIME")
local now = tonumber(clock[1])*1000 + math.floor(tonumber(clock[2])/1000)
local total = tonumber(redis.call("HGET",values,"total") or "0")
for _, key in ipairs(redis.call("ZRANGEBYSCORE",times,"-inf",now-60000)) do
  total = total - tonumber(redis.call("HGET",values,key) or "0")
  redis.call("HDEL",values,key)
end
redis.call("ZREMRANGEBYSCORE",times,"-inf",now-60000)
redis.call("HSET",values,"total",total)
if action == "settle" and redis.call("HEXISTS",values,id) == 0 then
  redis.call("EXPIRE",values,65)
  return 0
end
if action ~= "settle" then
  if redis.call("HEXISTS",values,id) == 0 and redis.call("ZCARD",times) >= rpm then
    return 1
  end
  if total + delta > tpm then return 2 end
  redis.call("ZADD",times,"NX",now,id)
end
redis.call("HINCRBY",values,id,delta)
redis.call("HINCRBY",values,"total",delta)
redis.call("EXPIRE",times,65)
redis.call("EXPIRE",values,65)
return 0
"""


class SharedWindow:
    def __init__(self, redis, tenant, settings):
        self.redis = redis
        self.settings = settings
        self.prefix = "strata:{" + tenant.encode().hex() + "}:"

    def admit(self):
        entry = uuid4().hex
        self.adjust(entry, 0)
        return entry

    def adjust(self, entry, delta, *, settle=False):
        try:
            code = self.redis.eval(
                WINDOW,
                2,
                self.prefix + "times",
                self.prefix + "values",
                "settle" if settle else "reserve",
                entry,
                delta,
                self.settings["rpm"],
                self.settings["tpm"],
            )
        except RedisError:
            raise HTTPException(503, "Quota store unavailable") from None
        if code:
            raise HTTPException(429, "Request limit" if code == 1 else "Token limit")
