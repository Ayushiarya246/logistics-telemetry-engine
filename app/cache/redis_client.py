import redis
import json

redis_pool = redis.ConnectionPool(host='localhost', port=6379, db=0, decode_responses=True)
redis_client = redis.Redis(connection_pool=redis_pool)

def get_cached_package(package_id: str):
    data = redis_client.get(f"package:{package_id}")
    if data:
        return json.loads(data)
    return None

def set_package_cache(package_id: str, payload_dict: dict, expiry_seconds=3600):
    if 'timestamp' in payload_dict and not isinstance(payload_dict['timestamp'], str):
        payload_dict['timestamp'] = payload_dict['timestamp'].isoformat()
        
    redis_client.setex(
        f"package:{package_id}",
        expiry_seconds,
        json.dumps(payload_dict)
    )