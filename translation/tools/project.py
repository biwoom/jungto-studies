"""프로젝트 v0.10. 고정된 입력판에 따라 기존 작업과 새 절차를 분리한다."""
import sys
from v05 import policy

def main(argv):
    if argv and argv[0] == 'isolate':
        from v10.isolation import main as isolate
        return isolate(argv[1:])
    if argv and argv[0] == 'review10':
        from v10.cli import main as review
        return review(argv[1:])
    if argv and argv[0] == 'publish10':
        from v10_public import main as publish
        return publish(argv[1:])
    if argv and argv[0] == 'verify10':
        from verify_v10 import main as verify
        return verify(argv[1:])
    if policy.public_install():
        from v05 import tasks, independent, models, term_guard, after_d2, js
        if argv == ['versions']:
            return policy.version_check()
        if argv == ['binding']:
            print(js(policy.current_binding()))
            return
        commands = {'task': tasks, 'model': models, 'd2': independent,
                    'terms': term_guard, 'learning': after_d2}
        if argv and argv[0] in commands:
            return commands[argv[0]].main(argv[1:])
        message = 'project.py versions | binding | task | model | terms | d2 | isolate | learning | review10 | publish10 | verify10'
        if argv in ([], ['--help'], ['-h']):
            print(message)
            return
        raise ValueError(message)
    from v05.cli import main as existing
    return existing(argv)

if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except (KeyError,ValueError,OSError,TypeError,AttributeError) as e:
        raise SystemExit('중지 · '+str(e))
