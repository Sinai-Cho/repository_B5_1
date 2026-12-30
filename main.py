"""Mini Redis CLI 진입점. 네트워크와 파일 저장 없이 REPL로 실행한다."""
import shlex

from redis_engine import MiniRedis


class MiniRedisCLI:
    """사용자 입력, 파싱, 오류 출력과 반복 실행을 담당한다."""

    def __init__(self):
        self.redis = MiniRedis()

    def _parse_input(self, line):
        """큰따옴표로 묶인 공백 포함 문자열을 단일 값으로 파싱."""
        try:
            return shlex.split(line)
        except ValueError:
            return None

    def _print_result(self, result):
        """결과가 비어 있지 않을 때 콘솔에 출력."""
        if result:
            print(result)

    def _handle_error(self):
        """잘못 닫힌 따옴표 등 사용자 입력 오류 처리."""
        self._print_result('(error) ERR invalid quoting')

    def run(self):
        """명령 입력 → 파싱 → 실행 → 결과 출력 반복."""
        print('=== Mini Redis CLI v2 ===')
        print('HELP: 명령어 확인 | EXIT: 종료')
        while True:
            try:
                line = input('mini-redis> ')
            except (KeyboardInterrupt, EOFError):
                print('\n종료합니다.')
                return
            args = self._parse_input(line)
            if args is None:
                self._handle_error()
                continue
            result = self.redis.execute(args)
            if result is None:
                print('종료합니다.')
                return
            self._print_result(result)


if __name__ == '__main__':
    MiniRedisCLI().run()
