"""Mini Redis 명령어 엔진: 문자열 저장, LRU 제거, TTL 만료, 메모리 통계.

실제 Redis 서버가 아닌 CLI 학습용 모의 구현이다. 파일 저장/네트워크 없음.
Python 3.8+; dict, set, collections 미사용.
"""
import math
import time

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap


OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"
INTEGER_ERROR = '(error) ERR value is not an integer or out of range'


class Entry:
    """하나의 키가 갖는 값, LRU 노드, TTL 예약 메타데이터."""

    def __init__(self, key, value, lru_node):
        self.key = key
        self.value = value
        self.lru_node = lru_node
        self.expire_at = None
        self.expire_token = 0


class MiniRedis:
    """명령어 실행 엔진; 보관은 HashMap, LRU는 이중 리스트, TTL은 최소 힙.

    SET/GET만 LRU 순서를 갱신한다. 키가 만료되면 사용 이력 갱신 없이 삭제한다.
    최대 용량 변경 시에도 즉시 LRU 제거를 수행한다.
    """

    def __init__(self, clock=None):
        self.clock = clock if clock is not None else time.monotonic
        self.data = HashMap()
        self.lru = DoublyLinkedList()
        self.expiry_heap = MinHeap()
        self.expiry_serial = 0
        self.used_memory = 0
        self.maxmemory = 0       # 0은 무제한
        self.evicted_keys = 0

    @staticmethod
    def _entry_size(key, value):
        """자료구조의 오버헤드를 제외한 UTF-8 키+값 바이트 수."""
        return len(key.encode('utf-8')) + len(value.encode('utf-8'))

    @staticmethod
    def _integer(text):
        """부호가 있는 64비트 정수만 허용한다. 실패 시 ValueError."""
        if not text:
            raise ValueError(INTEGER_ERROR)
        digits = text[1:] if text[0] in '+-' else text
        if not digits or not all('0' <= char <= '9' for char in digits):
            raise ValueError(INTEGER_ERROR)
        try:
            number = int(text)
        except ValueError:
            raise ValueError(INTEGER_ERROR)
        if number < -(2 ** 63) or number > 2 ** 63 - 1:
            raise ValueError(INTEGER_ERROR)
        return number

    @staticmethod
    def _quote(value):
        """문자열을 Redis 스타일의 따옴표 표현으로 출력한다."""
        escaped = value.replace('\\', '\\\\').replace('"', '\\"')
        escaped = escaped.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
        return '"' + escaped + '"'

    @staticmethod
    def _wrong(command):
        return "(error) ERR wrong number of arguments for '{}' command".format(command)

    def _remove_entry(self, key):
        """키 삭제를 한 군데에서 처리: 해시맵·LRU·TTL·메모리 동기화."""
        entry = self.data.remove(key)
        if entry is None:
            return False
        self.lru.remove_node(entry.lru_node)
        self.used_memory -= self._entry_size(entry.key, entry.value)
        entry.expire_at = None
        entry.expire_token = 0
        # 힙의 과거 예약은 지연 삭제. 참조 키/예약 번호를 대조해 무시한다.
        return True

    def _purge_expired(self):
        """가장 이른 예약부터 만료된 엔트리를 정리한다."""
        now = self.clock()
        while self.expiry_heap.size() > 0:
            first = self.expiry_heap.peek()
            if first[0] > now:
                break
            deadline, token, key = self.expiry_heap.pop()
            entry = self.data.get(key)
            if (entry is not None and entry.expire_token == token
                    and entry.expire_at == deadline):
                self._remove_entry(key)

    def _find_live(self, key):
        """현재 살아 있는 엔트리 반환; 없다면 None. LRU는 변경하지 않는다."""
        self._purge_expired()
        return self.data.get(key)

    def _touch_lru(self, entry):
        """키를 최근 사용 목록의 맨 앞으로 이동한다."""
        self.lru.move_to_front(entry.lru_node)

    def _evict_to_limit(self):
        """사용량이 제한 이하가 될 때까지 LRU 꼬리에서 키를 제거한다."""
        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            oldest_node = self.lru.tail.prev
            if oldest_node is self.lru.head:
                break
            self._remove_entry(oldest_node.data)
            self.evicted_keys += 1

    def set(self, key, value):
        """문자열 저장; 덮어쓰면 TTL 리셋, SET 성공 시 LRU 맨 앞으로."""
        cost = self._entry_size(key, value)
        # 단일 엔트리가 한도 초과면 기존 값/TTL을 변경하거나 다른 키를 퇴출하지 않는다.
        if self.maxmemory > 0 and cost > self.maxmemory:
            return OOM
        old = self._find_live(key)
        if old is None:
            lru_node = self.lru.insert_front(key)
            self.data.put(key, Entry(key, value, lru_node))
            self.used_memory += cost
        else:
            self.used_memory += cost - self._entry_size(old.key, old.value)
            old.value = value
            old.expire_at = None
            old.expire_token = 0
            self._touch_lru(old)
        self._evict_to_limit()
        return 'OK'

    def get(self, key):
        """값 반환. 키가 살아 있는 경우에만 LRU를 갱신."""
        entry = self._find_live(key)
        if entry is None:
            return '(nil)'
        self._touch_lru(entry)
        return self._quote(entry.value)

    def delete(self, key):
        """해시맵·LRU·TTL에서 제거하고 0 또는 1을 반환."""
        self._purge_expired()
        return '(integer) {}'.format(int(self._remove_entry(key)))

    def exists(self, key):
        """살아 있는 키의 존재 여부 반환; LRU는 갱신하지 않는다."""
        return '(integer) {}'.format(int(self._find_live(key) is not None))

    def dbsize(self):
        """만료 키 제거 후 현재 키 개수 반환."""
        self._purge_expired()
        return '(integer) {}'.format(self.data.size())

    def keys(self):
        """키 목록을 Redis 배열 형식으로 반환; 패턴 검색은 하지 않는다."""
        self._purge_expired()
        keys = self.data.keys()
        if not keys:
            return '(empty array)'
        return '\n'.join('{}) {}'.format(i, self._quote(key))
                         for i, key in enumerate(keys, 1))

    def config_set_maxmemory(self, number):
        """0 이상인 바이트 단위 한도 설정. 축소 시 즉시 LRU 제거."""
        try:
            limit = self._integer(number)
            if limit < 0:
                raise ValueError(INTEGER_ERROR)
        except ValueError:
            return INTEGER_ERROR
        self._purge_expired()
        self.maxmemory = limit
        self._evict_to_limit()
        return 'OK'

    def info_memory(self):
        """메모리 사용량, 제한, LRU 퇴출 키 개수를 보고."""
        self._purge_expired()
        return ('# Memory\nused_memory:{}\nmaxmemory:{}\nevicted_keys:{}'
                .format(self.used_memory, self.maxmemory, self.evicted_keys))

    def expire(self, key, number):
        """TTL 설정; 0 이하이면 즉시 삭제. 힙에는 유효 예약을 추가."""
        try:
            seconds = self._integer(number)
        except ValueError:
            return INTEGER_ERROR
        entry = self._find_live(key)
        if entry is None:
            return '(integer) 0'
        if seconds <= 0:
            self._remove_entry(key)
        else:
            self.expiry_serial += 1
            entry.expire_token = self.expiry_serial
            entry.expire_at = self.clock() + seconds
            self.expiry_heap.push((entry.expire_at, entry.expire_token, key))
        return '(integer) 1'

    def ttl(self, key):
        """-2: 없는 키, -1: TTL 없음, 0 이상: 남은 초(내림)."""
        entry = self._find_live(key)
        if entry is None:
            return '(integer) -2'
        if entry.expire_at is None:
            return '(integer) -1'
        remaining = entry.expire_at - self.clock()
        if remaining <= 0:
            self._remove_entry(key)
            return '(integer) -2'
        return '(integer) {}'.format(max(0, math.floor(remaining)))

    def execute(self, args):
        """파싱된 문자열 인자 목록을 실행하고 출력할 문자열을 돌려준다.

        None은 종료 명령, 빈 문자열은 공백 입력. 입력 파싱은 CLI의 책임이다.
        """
        if not args:
            return ''
        command = args[0].lower()
        if command in ('quit', 'exit'):
            return None if len(args) == 1 else self._wrong(command)
        if command == 'help':
            return HELP if len(args) == 1 else self._wrong(command)
        # 모든 명령 전 만료된 키 정리(키 기반 명령어의 공통 규칙).
        self._purge_expired()
        if command == 'set':
            return self.set(args[1], args[2]) if len(args) == 3 else self._wrong(command)
        if command == 'get':
            return self.get(args[1]) if len(args) == 2 else self._wrong(command)
        if command == 'del':
            return self.delete(args[1]) if len(args) == 2 else self._wrong(command)
        if command == 'exists':
            return self.exists(args[1]) if len(args) == 2 else self._wrong(command)
        if command == 'dbsize':
            return self.dbsize() if len(args) == 1 else self._wrong(command)
        if command == 'keys':
            return self.keys() if len(args) == 1 else self._wrong(command)
        if command == 'config':
            if len(args) == 4 and args[1].lower() == 'set' and args[2].lower() == 'maxmemory':
                return self.config_set_maxmemory(args[3])
            return self._wrong(command)
        if command == 'info':
            if len(args) == 2 and args[1].lower() == 'memory':
                return self.info_memory()
            return self._wrong(command)
        if command == 'expire':
            return self.expire(args[1], args[2]) if len(args) == 3 else self._wrong(command)
        if command == 'ttl':
            return self.ttl(args[1]) if len(args) == 2 else self._wrong(command)
        return "(error) ERR unknown command '{}'".format(args[0])


HELP = '''Mini Redis CLI v2 | 명령어 (대소문자 구분 없음)
  SET key value               문자열 저장, 성공 시 LRU 갱신 (덮어쓰면 TTL 해제)
  GET key                     조회, 성공 시 LRU 갱신
  DEL key                     삭제
  EXISTS key                  존재 여부 확인
  DBSIZE                      살아 있는 키 개수
  KEYS                        전체 키 출력 (패턴 검색 지원하지 않음)
  CONFIG SET maxmemory bytes  메모리 제한: 0 이상 정수, 0은 무제한
  INFO memory                 used_memory / maxmemory / evicted_keys
  EXPIRE key seconds          TTL 설정 (초)
  TTL key                     남은 유효기간 (-1 미설정, -2 없는 키)
  HELP                        도움말
  EXIT / QUIT                 종료
  예: SET greeting "Hello World"'''
