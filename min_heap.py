"""직접 구현한 이진 최소 힙. list는 인덱스 기반 트리 배열로 사용한다."""


class MinHeap:
    """작은 튜플이 먼저 나오는 최소 힙.

    TTL에는 (expire_at, token, key)를 넣는다. token은 과거 예약과
    최신 예약을 구분하기 위해 엔진에서 붙이는 값이다.
    """

    def __init__(self):
        self.items = []

    def push(self, item):
        """새 원소를 삽입하고 위로 재정렬한다. O(log n)."""
        self.items.append(item)
        self._heapify_up(len(self.items) - 1)

    def peek(self):
        """최솟값을 제거하지 않고 반환한다. O(1)."""
        return self.items[0] if self.items else None

    def pop(self):
        """최솟값을 제거·반환하고 아래로 재정렬한다. O(log n)."""
        if not self.items:
            return None
        minimum = self.items[0]
        last = self.items.pop()
        if self.items:
            self.items[0] = last
            self._heapify_down(0)
        return minimum

    def size(self):
        """예약 개수를 반환한다. O(1)."""
        return len(self.items)

    def _heapify_up(self, index):
        """자식이 부모보다 작을 때 교환하며 올라간다."""
        while index > 0:
            parent = (index - 1) // 2
            if self.items[parent] <= self.items[index]:
                break
            self.items[parent], self.items[index] = self.items[index], self.items[parent]
            index = parent

    def _heapify_down(self, index):
        """두 자식 중 더 작은 값과 교환하며 내려간다."""
        size = len(self.items)
        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index
            if left < size and self.items[left] < self.items[smallest]:
                smallest = left
            if right < size and self.items[right] < self.items[smallest]:
                smallest = right
            if smallest == index:
                return
            self.items[index], self.items[smallest] = self.items[smallest], self.items[index]
            index = smallest
