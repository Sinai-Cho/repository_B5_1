"""체이닝 기반 해시맵. dict/set/collections 사용 없음.

list는 '버킷 번호로 접근하는 배열'로만 사용한다.
각 버킷의 데이터는 직접 구현한 DoublyLinkedList에 보관한다.
"""
from doubly_linked_list import DoublyLinkedList


class HashMap:
    """UTF-8 다항식 해시 + 이중 연결 리스트 체이닝.

    평균 put/get/remove/contains는 O(1); 최악은 O(n).
    버킷 확장 직후의 put은 O(n)일 수 있다(분할 상환 평균 O(1)).
    """

    def __init__(self, capacity=8):
        if capacity < 2:
            capacity = 2
        self.buckets = [DoublyLinkedList() for _ in range(capacity)]
        self.count = 0
        self.load_factor_threshold = 0.75

    def _hash(self, key):
        """UTF-8 바이트를 순서대로 섞는 직접 설계한 64비트 해시."""
        number = 0
        for byte in key.encode('utf-8'):
            number = (number * 131 + byte) & 0xFFFFFFFFFFFFFFFF
        return number

    def _bucket_index(self, key):
        """해시값을 현재 버킷 개수로 나누어 인덱스를 구한다."""
        return self._hash(key) % len(self.buckets)

    def _find(self, key):
        """한 버킷의 연결 리스트를 탐색하여 (버킷, 노드)를 반환."""
        bucket = self.buckets[self._bucket_index(key)]
        node = bucket.head.next
        while node is not bucket.tail:
            if node.data[0] == key:
                return bucket, node
            node = node.next
        return bucket, None

    def put(self, key, value):
        """새 키를 삽입하거나 기존 값을 갱신한다."""
        bucket, node = self._find(key)
        if node is not None:
            node.data = (key, value)
            return
        bucket.insert_back((key, value))
        self.count += 1
        if self.count / len(self.buckets) > self.load_factor_threshold:
            self._resize()

    def _resize(self):
        """버킷 2배 확장 후 모든 키를 새 위치로 재배치한다. O(n)."""
        old_buckets = self.buckets
        self.buckets = [DoublyLinkedList() for _ in range(len(old_buckets) * 2)]
        for old_bucket in old_buckets:
            node = old_bucket.head.next
            while node is not old_bucket.tail:
                key, value = node.data
                new_bucket = self.buckets[self._bucket_index(key)]
                new_bucket.insert_back((key, value))
                node = node.next

    def get(self, key):
        """키가 없으면 None, 있으면 값을 반환한다."""
        _, node = self._find(key)
        return None if node is None else node.data[1]

    def remove(self, key):
        """키가 있으면 제거하고 값을 돌려준다. 없으면 None."""
        bucket, node = self._find(key)
        if node is None:
            return None
        value = node.data[1]
        bucket.remove_node(node)
        self.count -= 1
        return value

    def contains(self, key):
        """키 존재 여부 반환."""
        _, node = self._find(key)
        return node is not None

    def keys(self):
        """전체 키를 배열 형태로 반환한다. O(n+버킷 수)."""
        result = []
        for bucket in self.buckets:
            node = bucket.head.next
            while node is not bucket.tail:
                result.append(node.data[0])
                node = node.next
        return result

    def size(self):
        """키 개수 반환. O(1)."""
        return self.count
