# Mini Redis CLI v2 — 최종 과제 제출본

Python 3.8+ 표준 라이브러리만으로 만든 **네트워크 연결 없는 학습용 Redis CLI**입니다. `dict`, `set`, `collections`를 사용하지 않고 **이중 연결 리스트·체이닝 해시맵·최소 힙을 직접 구현**했습니다. 값은 문자열만 지원하며 프로그램 종료 시 사라집니다.

## 1. 실행 방법

압축을 풀고 **이 파일과 `main.py`가 있는 폴더**에서 터미널을 엽니다.

```bash
python3 main.py
```

Windows에서 Python 실행 명령어가 `python`이라면 `python main.py`를 사용합니다.

입력창에는 `mini-redis> `가 표시됩니다. 명령어를 입력하고 Enter를 누르면 즉시 결과가 출력됩니다. 대소문자는 구분하지 않습니다.

```text
mini-redis> SET name "Alice Kim"
OK
mini-redis> GET name
"Alice Kim"
mini-redis> EXISTS name
(integer) 1
mini-redis> DBSIZE
(integer) 1
mini-redis> KEYS
1) "name"
mini-redis> DEL name
(integer) 1
mini-redis> GET name
(nil)
mini-redis> quit
종료합니다.
```

공백 없는 문자열(`SET name Alice`)과 **큰따옴표로 묶은 문자열**(`SET name "Alice Kim"`)을 지원합니다. 한글도 지원합니다.

## 2. 폴더 구성과 클래스 책임

| 파일 | 클래스 | 역할 |
|---|---|---|
| `doubly_linked_list.py` | `Node`, `DoublyLinkedList` | `prev`/`next`/`data` 노드, O(1) 삽입·삭제·이동 |
| `hash_map.py` | `HashMap` | 직접 설계한 해시 함수, 연결 리스트 체이닝, 로드 팩터 확장 |
| `min_heap.py` | `MinHeap` | 이진 최소 힙, 만료 일정 우선순위 관리 |
| `redis_engine.py` | `Entry`, `MiniRedis` | 문자열 명령어, LRU·TTL·메모리 정책, Redis 출력 |
| `main.py` | `MiniRedisCLI` | 입력 파싱, 반복 실행(REPL), 콘솔 출력 및 입력 오류 |
| `test_mini_redis.py` | 테스트 클래스 | 자동화된 자료구조·명령어·경계 조건 검증 |
| `README.md` | 설명 문서 | 프로그램 사용법, 설계와 제약 사항 |

**데이터 흐름:** `main.py`가 입력을 `shlex.split`으로 파싱 → `MiniRedis.execute(인자목록)` → 자료구조 호출 → Redis 스타일 문자열 반환 → `main.py` 출력.

## 3. 제공 명령어 10가지

| 명령어 | 예시 | 결과/기능 |
|---|---|---|
| `SET key value` | `SET a hello` | `OK`, 새 데이터 저장/덮어쓰기, LRU 갱신, 기존 TTL 해제 |
| `GET key` | `GET a` | `"hello"` 또는 `(nil)`; 성공 시 LRU 갱신 |
| `DEL key` | `DEL a` | `(integer) 1` 성공, `(integer) 0` 없음 |
| `EXISTS key` | `EXISTS a` | `(integer) 1`/`0` |
| `DBSIZE` | `DBSIZE` | `(integer) N` |
| `KEYS` | `KEYS` | 전체 키 목록 또는 `(empty array)` |
| `CONFIG SET maxmemory bytes` | `CONFIG SET maxmemory 10` | `OK`, 용량 제한 설정 (0은 무제한) |
| `INFO memory` | `INFO memory` | `used_memory`, `maxmemory`, `evicted_keys` |
| `EXPIRE key seconds` | `EXPIRE a 30` | 키가 존재하면 `(integer) 1`, 없으면 `0` |
| `TTL key` | `TTL a` | 남은 정수 초, `-1` 만료 없음, `-2` 키 없음 |

추가 입력: `HELP`, `EXIT`, `QUIT`. **`KEYS *`는 지원하지 않습니다.** 과제에 따라 **패턴 검색을 구현하지 않았기 때문**입니다. 기존 v2에서 제공하던 `DVSIZE` 별칭도 제거했습니다. 올바른 명령은 `DBSIZE`입니다.

### 오류 예시

```text
mini-redis> ABC
(error) ERR unknown command 'ABC'
mini-redis> GET
(error) ERR wrong number of arguments for 'get' command
mini-redis> EXPIRE a abc
(error) ERR value is not an integer or out of range
mini-redis> CONFIG SET maxmemory -1
(error) ERR value is not an integer or out of range
```

메모리 제한보다 키와 값을 합친 **단일 엔트리**가 크면 `(error) OOM command not allowed when used_memory > 'maxmemory'`를 출력합니다. 이 경우 이전 데이터와 TTL을 변경하지 않습니다.

## 4. 자료구조 설계 및 시간 복잡도

### 이중 연결 리스트

각 노드는 `prev`, `next`, `data`를 가집니다. 머리/꼬리는 **더미 노드**입니다.

- `insert_front`, `insert_back`, `remove_front`, `remove_back`, `remove_node`, `move_to_front`: **O(1)**.
- 단, **제거/이동할 `Node` 객체를 이미 알고 있을 때**의 복잡도입니다. 노드를 찾는 별도의 검색은 포함되지 않습니다.
- 해시맵의 체이닝 버킷과 LRU 목록은 서로 **다른 연결 리스트 인스턴스**입니다.

### 체이닝 해시맵

- `HashMap._hash()`는 UTF-8 바이트를 차례로 읽고 `hash = (hash * 131 + byte) & 0xFFFFFFFFFFFFFFFF`를 계산합니다.
- 버킷 위치는 `hash % 버킷 수`입니다.
- 두 키의 버킷 위치가 같으면 같은 버킷의 `DoublyLinkedList`에 둘 다 보관합니다(체이닝).
- 로드 팩터는 **키 개수 / 버킷 수**이며, **0.75 초과** 시 버킷을 **2배** 늘리고 키를 전부 재배치합니다(리해싱).
- `put`, `get`, `remove`, `contains`: 평균 O(1), 해시 충돌이 심하면 최악 O(n). 확장 순간의 재배치는 O(n)입니다. `keys`는 전체 목록을 수집하므로 O(n + 버킷 수)입니다.

### 최소 힙

- `MinHeap`은 이진 트리를 `list`의 인덱스로 표현합니다. `push()`는 `_heapify_up`, `pop()`은 `_heapify_down`을 호출합니다.
- `peek` O(1), `push`/`pop` O(log n), `size` O(1).
- TTL 예약 원소는 `(expire_at, token, key)`입니다. 튜플의 첫 번째 값인 **만료 시각이 작은 것부터** 확인합니다.

## 5. LRU·TTL·메모리 관리의 연결

### LRU (Least Recently Used)

LRU 연결 리스트의 **앞쪽이 가장 최근 사용**, **뒤쪽이 가장 오래 미사용**입니다.

- `SET` 성공/`GET` 성공 → 관련 노드를 앞쪽으로 이동.
- `EXISTS`, `TTL`, `KEYS`, `DBSIZE` → LRU 갱신 없음.
- 용량 초과 시 `lru.tail.prev`를 반복해서 제거.
- 퇴출할 때에만 `evicted_keys` 증가. `DEL`과 TTL 만료는 퇴출로 세지 않습니다.

예: `maxmemory = 10` 바이트인 경우

```text
SET a 1234      # 키 a(1바이트) + 값 1234(4바이트) = 5바이트
SET b 1234      # 현재 10바이트, 가장 최근 사용은 b
GET a           # a가 가장 최근 사용으로 변경
SET c 12        # c(3바이트) 추가 → 총 13바이트 → b 퇴출 → 8바이트
INFO memory     # used_memory:8, maxmemory:10, evicted_keys:1
```

### 메모리 계산

`used_memory = Σ [len(key.encode('utf-8')) + len(value.encode('utf-8'))]`.

- 노드/포인터/버킷/힙 같은 자료구조 오버헤드는 계산하지 않습니다.
- 한글 등 다중 바이트 문자도 정확하게 계산합니다.
- 기존 값 덮어쓰기: 이전 엔트리 크기를 빼고 새 크기를 더합니다.
- 삭제/만료/퇴출: 해당 키+값의 크기를 차감합니다.
- 단일 엔트리의 크기가 설정 한도를 초과하면 **아예 저장하지 않고 OOM**을 반환합니다. 따라서 불필요한 다른 키의 퇴출도 발생하지 않습니다.
- `CONFIG SET maxmemory`로 한도를 낮추면 즉시 오래된 키부터 퇴출합니다.

### TTL (Time To Live)

- `EXPIRE a 30`은 30초 뒤 만료될 시각을 계산하여 최소 힙에 예약합니다.
- 시간이 지난 예약부터 `MinHeap.peek()`로 확인, `pop()` 후 유효한 예약만 실제로 삭제합니다.
- `EXPIRE` 재설정, `DEL`, `SET` 덮어쓰기 후 남는 **옛 힙 예약은 토큰 검사로 무시**합니다(지연 삭제).
- 힙 속의 **무효 예약 원소는 만료 시각이 될 때까지 물리적으로 남을 수 있습니다**. 하지만 이는 데이터 키·TTL 상태가 유지된다는 의미가 아닙니다. 기존 상태가 삭제/무효화된 것입니다.
- 별도 스레드는 사용하지 않습니다. 사용자가 명령어를 실행하면 먼저 만료된 항목을 정리합니다.
- `EXPIRE key 0`이나 음수 초는 즉시 삭제하며, 만료된 키는 GET에서 `(nil)`이고 LRU를 갱신하지 않습니다.

## 6. 자동 테스트 실행

```bash
python3 -m unittest -v test_mini_redis.py
```

검증 범위: 연결 리스트 삽입/이동/삭제, 충돌 해결, 해시맵 0.75 경계와 리해싱, 힙 정렬, 10가지 명령어, 키 목록, LRU 갱신 정책, 메모리 계산, 한글 UTF-8, 단일 키 OOM, 기존 값/TTL 보호, TTL 만료·재설정·삭제·재삽입, 정수/인자 오류, CLI 따옴표 처리와 종료 동작. **실행 시간 테스트는 O(1) 복잡도의 수학적 증명이 아닙니다.** 알고리즘 구조를 보고 복잡도를 설명해야 합니다.

## 7. 과제 제약 사항 점검

- `dict`, `set`, `collections` 미사용. `list`는 버킷 배열·최소 힙 저장 배열과 키 목록 반환, 테스트에서만 사용.
- 이중 연결 리스트, 해시맵, 힙은 각자 독립적인 파일.
- 자료구조 메서드·핵심 엔진·CLI에는 설명용 docstring 포함.
- 네트워크 통신, 파일 저장, Redis의 List/Set/Sorted Set, 멀티스레드/락 구현 없음.
- 실제 Redis의 메모리 오버헤드나 네트워크 프로토콜을 복제하지 않습니다. **교육용 CLI 모의 구현**입니다.

## 8. 발표 때 설명할 핵심 요점

1. **해시맵:** 키의 UTF-8 바이트로 해시를 계산하고 같은 버킷에 부딪히는 키는 이중 연결 리스트로 체이닝한다.
2. **O(1) LRU:** 해시맵은 키로 Entry를 평균 O(1)에 찾고 Entry에 저장한 `lru_node` 참조로 연결 리스트의 해당 노드를 O(1)에 이동한다.
3. **최소 힙 TTL:** 만료 시각이 제일 빠른 예약을 O(1)에 확인하고 O(log n)에 꺼낸다. 옛 예약은 토큰으로 판별한다.
4. **LRU 메모리 제거:** SET 후 `used_memory`를 갱신하고 한도를 넘으면 가장 오래 사용하지 않은 키부터 제거한다. 각 삭제 시 해시맵/LRU/TTL 상태와 사용량을 함께 정리한다.
