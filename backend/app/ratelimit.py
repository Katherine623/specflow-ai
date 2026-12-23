"""程序內的滑動視窗計數。不匯入資料庫，Lambda 在擁有者驗證前也能使用。"""

from collections import OrderedDict, deque


class Window:
    """每個鍵保留 60 秒內的請求時間。額滿時只淘汰同一個計數器裡最久未使用的鍵。"""

    def __init__(self, capacity=4096, seconds=60):
        self.capacity = capacity
        self.seconds = seconds
        self.buckets = OrderedDict()

    def exceeded(self, key, limit, t):
        bucket = self.buckets.get(key)
        if bucket is None:
            while len(self.buckets) >= self.capacity:
                self.buckets.popitem(last=False)
            bucket = self.buckets[key] = deque()
        else:
            self.buckets.move_to_end(key)
        while bucket and bucket[0] <= t - self.seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            return True
        bucket.append(t)
        return False

    def clear(self):
        self.buckets.clear()
