"""실행: python -m unittest -v test_mini_redis.py (Python 3.8+)"""
import contextlib
import io
import unittest
from unittest.mock import patch

from doubly_linked_list import DoublyLinkedList
from hash_map import HashMap
from min_heap import MinHeap
from main import MiniRedisCLI
from redis_engine import Entry, MiniRedis, INTEGER_ERROR, OOM


class LinkedListTests(unittest.TestCase):
    def test_insert_move_remove_all_methods(self):
        linked = DoublyLinkedList()
        a = linked.insert_front('a')
        b = linked.insert_back('b')
        c = linked.insert_back('c')
        self.assertEqual(linked.size(), 3)
        self.assertIs(a.next, b)
        self.assertIs(b.prev, a)
        linked.move_to_front(c)
        self.assertIs(linked.head.next, c)
        self.assertIs(c.next, a)
        self.assertEqual(linked.remove_front(), 'c')
        self.assertEqual(linked.remove_back(), 'b')
        self.assertEqual(linked.remove_node(a), 'a')
        self.assertEqual(linked.size(), 0)
        self.assertIs(linked.head.next, linked.tail)
        self.assertIs(linked.tail.prev, linked.head)

    def test_empty_and_repeated_move(self):
        linked = DoublyLinkedList()
        self.assertIsNone(linked.remove_front())
        self.assertIsNone(linked.remove_back())
        node = linked.insert_front('one')
        linked.move_to_front(node)
        self.assertEqual(linked.size(), 1)
        self.assertEqual(linked.remove_node(node), 'one')
        self.assertIsNone(linked.remove_node(node))

    def test_large_size_pointer_consistency(self):
        linked = DoublyLinkedList()
        nodes = []
        for i in range(10000):
            nodes.append(linked.insert_back(i))
        linked.move_to_front(nodes[5000])
        self.assertIs(linked.head.next, nodes[5000])
        linked.remove_node(nodes[9999])
        self.assertEqual(linked.size(), 9999)
        self.assertIs(linked.tail.prev, nodes[9998])
        # 데이터 크기별 정상 연결을 확인; 실제 실행 시간만으로 O(1)을 증명하지 않는다.


class HashMapTests(unittest.TestCase):
    def test_collision_with_chaining(self):
        table = HashMap(8)
        self.assertEqual(table._bucket_index('A'), 1)
        self.assertEqual(table._bucket_index('I'), 1)
        table.put('A', 'apple')
        table.put('I', 'ice')
        self.assertEqual(table.get('A'), 'apple')
        self.assertEqual(table.get('I'), 'ice')
        self.assertEqual(table.size(), 2)
        self.assertEqual(table.buckets[1].size(), 2)
        self.assertEqual(table.remove('A'), 'apple')
        self.assertEqual(table.get('I'), 'ice')

    def test_resize_at_strictly_above_075_and_rehash(self):
        table = HashMap(8)
        for i in range(6):
            table.put('k' + str(i), i)
        self.assertEqual(len(table.buckets), 8)
        table.put('k6', 6)
        self.assertEqual(len(table.buckets), 16)
        table.put('k0', 100)
        self.assertEqual(table.size(), 7)
        for i in range(7):
            self.assertEqual(table.get('k' + str(i)), 100 if i == 0 else i)
        self.assertEqual(len(table.keys()), 7)

    def test_growth_many_and_missing(self):
        table = HashMap(2)
        for i in range(100):
            table.put('키' + str(i), '값' + str(i))
        self.assertEqual(table.size(), 100)
        for i in range(100):
            self.assertEqual(table.get('키' + str(i)), '값' + str(i))
        self.assertFalse(table.contains('없음'))
        self.assertIsNone(table.remove('없음'))
        self.assertEqual(table.remove('키10'), '값10')
        self.assertFalse(table.contains('키10'))


class HeapTests(unittest.TestCase):
    def test_heap_order_and_equal_deadlines(self):
        heap = MinHeap()
        for item in [(12, 1, 'a'), (3, 2, 'b'), (3, 1, 'c'), (8, 4, 'd')]:
            heap.push(item)
        self.assertEqual(heap.peek(), (3, 1, 'c'))
        self.assertEqual(heap.size(), 4)
        self.assertEqual([heap.pop() for _ in range(4)],
                         [(3, 1, 'c'), (3, 2, 'b'), (8, 4, 'd'), (12, 1, 'a')])
        self.assertIsNone(heap.peek())
        self.assertIsNone(heap.pop())

    def test_heap_reorders_many(self):
        heap = MinHeap()
        for i in range(100, 0, -1):
            heap.push((i, 'k' + str(i)))
        for i in range(1, 101):
            self.assertEqual(heap.pop()[0], i)


class RedisTests(unittest.TestCase):
    def setUp(self):
        self.now = [1000.0]
        self.redis = MiniRedis(clock=lambda: self.now[0])

    def cmd(self, line):
        import shlex
        return self.redis.execute(shlex.split(line))

    def test_string_commands(self):
        self.assertEqual(self.cmd('SET name "Alice Kim"'), 'OK')
        self.assertEqual(self.cmd('GET name'), '"Alice Kim"')
        self.assertEqual(self.cmd('EXISTS name'), '(integer) 1')
        self.assertEqual(self.cmd('DBSIZE'), '(integer) 1')
        self.assertEqual(self.cmd('KEYS'), '1) "name"')
        self.assertEqual(self.cmd('DEL name'), '(integer) 1')
        self.assertEqual(self.cmd('DEL name'), '(integer) 0')
        self.assertEqual(self.cmd('GET name'), '(nil)')
        self.assertEqual(self.cmd('EXISTS name'), '(integer) 0')
        self.assertEqual(self.cmd('DBSIZE'), '(integer) 0')
        self.assertEqual(self.cmd('KEYS'), '(empty array)')

    def test_keys_requires_no_pattern(self):
        self.assertEqual(self.cmd('KEYS *'),
                         "(error) ERR wrong number of arguments for 'keys' command")
        self.cmd('SET a 1')
        self.cmd('SET b 2')
        result = self.cmd('KEYS')
        self.assertIn('"a"', result)
        self.assertIn('"b"', result)
        self.assertEqual(len(result.splitlines()), 2)

    def test_lru_get_and_set_touch(self):
        self.cmd('CONFIG SET maxmemory 10')
        self.cmd('SET a 1234')  # 5
        self.cmd('SET b 1234')  # 5
        self.cmd('GET a')        # a 최근
        self.cmd('SET c 12')     # 3, b 퇴출
        self.assertEqual(self.cmd('GET b'), '(nil)')
        self.assertEqual(self.cmd('GET a'), '"1234"')
        self.assertEqual(self.cmd('GET c'), '"12"')
        self.assertIn('used_memory:8', self.cmd('INFO memory'))
        self.assertIn('evicted_keys:1', self.cmd('INFO memory'))

    def test_exists_ttl_do_not_touch_lru(self):
        self.cmd('CONFIG SET maxmemory 10')
        self.cmd('SET a 1234')
        self.cmd('SET b 1234')
        self.cmd('EXISTS a')
        self.cmd('TTL a')
        self.cmd('SET c 12')
        self.assertEqual(self.cmd('GET a'), '(nil)')
        self.assertEqual(self.cmd('GET b'), '"1234"')

    def test_set_overwrite_resets_ttl_and_accounts_bytes(self):
        self.cmd('SET 한 글')   # 3+3 = 6
        self.assertIn('used_memory:6', self.cmd('INFO memory'))
        self.cmd('EXPIRE 한 5')
        self.cmd('SET 한 "가나다"')  # 3+9=12
        self.assertIn('used_memory:12', self.cmd('INFO memory'))
        self.assertEqual(self.cmd('TTL 한'), '(integer) -1')
        self.now[0] += 6
        self.assertEqual(self.cmd('GET 한'), '"가나다"')

    def test_single_entry_oom_keeps_old_value_ttl_and_other_keys(self):
        self.cmd('CONFIG SET maxmemory 12')
        self.cmd('SET a 1234')
        self.cmd('EXPIRE a 10')
        self.cmd('SET b 12')
        self.assertEqual(self.cmd('SET a 123456789012'), OOM)  # 1+12=13
        self.assertEqual(self.cmd('GET a'), '"1234"')
        self.assertEqual(self.cmd('TTL a'), '(integer) 10')
        self.assertEqual(self.cmd('EXISTS b'), '(integer) 1')
        self.assertIn('evicted_keys:0', self.cmd('INFO memory'))

    def test_config_shrink_evicts_at_once(self):
        for letter in 'abc':
            self.cmd('SET ' + letter + ' 123')
        self.cmd('GET a')
        self.assertEqual(self.cmd('CONFIG SET maxmemory 8'), 'OK')
        self.assertEqual(self.cmd('GET b'), '(nil)')
        self.assertEqual(self.cmd('GET a'), '"123"')
        self.assertEqual(self.cmd('GET c'), '"123"')
        self.assertIn('evicted_keys:1', self.cmd('INFO memory'))

    def test_ttl_missing_zero_negative_and_expired(self):
        self.assertEqual(self.cmd('EXPIRE missing 5'), '(integer) 0')
        self.assertEqual(self.cmd('TTL missing'), '(integer) -2')
        self.cmd('SET a yes')
        self.assertEqual(self.cmd('TTL a'), '(integer) -1')
        self.assertEqual(self.cmd('EXPIRE a 5'), '(integer) 1')
        self.now[0] += 2
        self.assertEqual(self.cmd('TTL a'), '(integer) 3')
        self.now[0] += 3
        self.assertEqual(self.cmd('GET a'), '(nil)')
        self.assertEqual(self.cmd('TTL a'), '(integer) -2')
        self.assertEqual(self.cmd('DBSIZE'), '(integer) 0')
        self.cmd('SET a x')
        self.assertEqual(self.cmd('EXPIRE a -1'), '(integer) 1')
        self.assertEqual(self.cmd('EXISTS a'), '(integer) 0')

    def test_ttl_reassignment_and_delete_reinsert(self):
        self.cmd('SET a x')
        self.cmd('EXPIRE a 3')
        self.cmd('EXPIRE a 10')
        self.now[0] += 4
        self.assertEqual(self.cmd('GET a'), '"x"')
        self.assertEqual(self.cmd('TTL a'), '(integer) 6')
        self.assertEqual(self.cmd('DEL a'), '(integer) 1')
        self.cmd('SET a y')
        self.now[0] += 7
        self.assertEqual(self.cmd('GET a'), '"y"')
        self.assertEqual(self.redis.expiry_heap.size(), 0)

    def test_expiration_not_counted_as_eviction(self):
        self.cmd('SET a x')
        self.cmd('EXPIRE a 1')
        self.now[0] += 2
        self.assertEqual(self.cmd('DBSIZE'), '(integer) 0')
        self.assertIn('used_memory:0', self.cmd('INFO memory'))
        self.assertIn('evicted_keys:0', self.cmd('INFO memory'))

    def test_config_and_numeric_error(self):
        self.assertEqual(self.cmd('CONFIG SET maxmemory 0'), 'OK')
        self.assertEqual(self.cmd('CONFIG SET maxmemory -1'), INTEGER_ERROR)
        self.assertEqual(self.cmd('CONFIG SET maxmemory 1mb'), INTEGER_ERROR)
        self.assertEqual(self.cmd('CONFIG SET maxmemory 9223372036854775808'), INTEGER_ERROR)
        self.assertEqual(self.cmd('EXPIRE a 1.2'), INTEGER_ERROR)
        self.assertEqual(self.cmd('EXPIRE a +2'), '(integer) 0')

    def test_errors_and_exit(self):
        self.assertEqual(self.cmd('WHAT'), "(error) ERR unknown command 'WHAT'")
        self.assertEqual(self.cmd('SET a'), "(error) ERR wrong number of arguments for 'set' command")
        self.assertEqual(self.cmd('GET'), "(error) ERR wrong number of arguments for 'get' command")
        self.assertEqual(self.cmd('INFO cpu'), "(error) ERR wrong number of arguments for 'info' command")
        self.assertEqual(self.cmd('DVSIZE'), "(error) ERR unknown command 'DVSIZE'")
        self.assertIsNone(self.cmd('EXIT'))
        self.assertIsNone(self.cmd('quit'))


class CLITests(unittest.TestCase):
    def test_interactive_loop_quotes_and_exit(self):
        cli = MiniRedisCLI()
        output = io.StringIO()
        with patch('builtins.input', side_effect=['SET greeting "Hello World"', 'GET greeting', 'quit']):
            with contextlib.redirect_stdout(output):
                cli.run()
        text = output.getvalue()
        self.assertIn('OK', text)
        self.assertIn('"Hello World"', text)
        self.assertIn('종료합니다.', text)

    def test_invalid_quoting_and_eof(self):
        cli = MiniRedisCLI()
        output = io.StringIO()
        with patch('builtins.input', side_effect=['SET a "open', EOFError()]):
            with contextlib.redirect_stdout(output):
                cli.run()
        self.assertIn('(error) ERR invalid quoting', output.getvalue())


if __name__ == '__main__':
    unittest.main()
