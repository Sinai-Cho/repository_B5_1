"""직접 구현한 이중 연결 리스트. 지정 노드의 삽입·삭제·이동은 O(1)."""


class Node:
    """prev, next, data를 보관하는 하나의 노드."""

    def __init__(self, data):
        self.prev = None
        self.next = None
        self.data = data


class DoublyLinkedList:
    """머리/꼬리 더미 노드를 이용하는 이중 연결 리스트.

    탐색은 이 클래스의 역할이 아니다. 이미 가지고 있는 Node 참조로
    삭제·이동할 때 데이터 개수와 관계없이 O(1)이다.
    """

    def __init__(self):
        self.head = Node(None)
        self.tail = Node(None)
        self.head.next = self.tail
        self.tail.prev = self.head
        self.length = 0

    def _insert_between(self, node, left, right):
        """두 인접 노드 사이에 node를 연결한다. O(1)."""
        node.prev = left
        node.next = right
        left.next = node
        right.prev = node
        self.length += 1
        return node

    def insert_front(self, data):
        """맨 앞에 새 노드를 넣고 노드 참조를 돌려준다. O(1)."""
        return self._insert_between(Node(data), self.head, self.head.next)

    def insert_back(self, data):
        """맨 뒤에 새 노드를 넣고 노드 참조를 돌려준다. O(1)."""
        return self._insert_between(Node(data), self.tail.prev, self.tail)

    def remove_node(self, node):
        """이미 알고 있는 일반 노드를 제거한다. O(1)."""
        if (node is None or node is self.head or node is self.tail
                or node.prev is None or node.next is None):
            return None
        node.prev.next = node.next
        node.next.prev = node.prev
        node.prev = None
        node.next = None
        self.length -= 1
        return node.data

    def remove_front(self):
        """첫 일반 노드를 제거하고 데이터를 반환한다. O(1)."""
        if self.length == 0:
            return None
        return self.remove_node(self.head.next)

    def remove_back(self):
        """마지막 일반 노드를 제거하고 데이터를 반환한다. O(1)."""
        if self.length == 0:
            return None
        return self.remove_node(self.tail.prev)

    def move_to_front(self, node):
        """이미 알고 있는 노드를 맨 앞으로 이동한다. O(1)."""
        if (node is None or node is self.head or node is self.tail
                or node.prev is None or node.next is None):
            return
        if node.prev is self.head:
            return
        self.remove_node(node)
        self._insert_between(node, self.head, self.head.next)

    def size(self):
        """노드 개수를 즉시 반환한다. O(1)."""
        return self.length
