
db_index = {}
def set_val(key, age):
    with open('db.txt', 'a') as f:
        position = f.tell()
        f.write(f'{key}:{age}\n')   
        db_index[key] = position
        return position
    
def get_val(key):
    position = db_index.get(key)
    if position is None:
        return None
    with open('db.txt', 'r') as f:
        f.seek(position)
        line = f.readline()
        key, age = line.strip().split(':')
        if age == 'TOMBSTONE':
            return None, None
        return key, age
    
def rebuild_index():
    with open('db.txt', 'r') as f:
        while True:
            position = f.tell()
            line = f.readline()
            if len(line) == 0:
                break
            key, age = line.strip().split(':')
            db_index[key] = position

rebuild_index()

def delete_val(key):
    position = db_index.get(key)
    if position is None:
        return False  
    with open('db.txt', 'a') as f:
        position = f.tell()
        f.write(f'{key}:TOMBSTONE\n')
        db_index[key] = position
    return True



input_data = input("Enter key and age (key:age): ")
key, age = input_data.split(':')    
set_val(key, age)
retrieved_key, retrieved_age = get_val(key)
print(f"Retrieved key: {retrieved_key}, Retrieved age: {retrieved_age}")

input_key = input("Enter key to retrieve: ")
retrieved_key, retrieved_age = get_val(input_key)
if retrieved_key is not None:
    print(f"Retrieved key: {retrieved_key}, Retrieved age: {retrieved_age}")
else:    print("Key not found.")    

delete_key = input("Enter key to delete: ")
if delete_val(delete_key):
    print(f"Key '{delete_key}' deleted successfully.")