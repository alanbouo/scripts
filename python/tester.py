import time
import subprocess
import sys
import json
import os
import tempfile
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

OPENAI_KEY = os.getenv('OPENAI_KEY')
xAI_KEY = os.getenv('xAI_KEY')
def test_implementation(code):
    print("Running test_implementation")
    temp_dir = tempfile.mkdtemp()
    print(f"Temp dir: {temp_dir}")
    script_path = os.path.join(temp_dir, "tic_tac_toe.py")
    with open(script_path, 'w') as f:
        f.write(code)

    results = []
    results.append({'test_name': 'Game playability', 'passed': False})

    try:
        print("Starting try block")
        # First check syntax
        try:
            compile(code, '<string>', 'exec')
        except SyntaxError as e:
            results = [{'test_name': 'Game playability', 'passed': False, 'error': f'SyntaxError in extracted code: {e}'}]
            return results

        import subprocess
        import sys
        test_code = '''

'''
        result = subprocess.run([sys.executable, "-c", code + test_code], capture_output=True, text=True, timeout=120)
        if result.returncode == 0 and 'SUCCESS' in result.stdout:
            results = [{'test_name': 'Game playability', 'passed': True}]
        else:
            results = [{'test_name': 'Game playability', 'passed': False, 'error': result.stdout + result.stderr}]
    except Exception as e:
        results = [{'test_name': 'Game playability', 'passed': False, 'error': str(e)}]

    import shutil
    shutil.rmtree(temp_dir)
    return results

def main():
    models = [
        ("GPT-5", OPENAI_KEY, "https://api.openai.com/v1", "gpt-5"),
        ("Grok", xAI_KEY, "https://api.x.ai/v1", "grok-4-fast-non-reasoning")
    ]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    stats = {model[0]: {'response_times': [], 'success_rates': []} for model in models}

    for run in range(1, 1 + 1):
        print(f"\n--- TicTacToe Test Run {run} at {timestamp} ---")

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {executor.submit(run_llm_query, model, PROMPT): model[0] for model in models}
            for future in as_completed(futures):
                model_name = futures[future]
                try:
                    name, response, response_time = future.result()
                    stats[name]['response_times'].append(response_time)
                    if response:
                        code = extract_code_from_response(response)
                        test_results = test_implementation(code)
                        save_output(timestamp, run, name, response, code, test_results, response_time)
                        passed_count = sum(1 for r in test_results if r['passed'])
                        success_rate = passed_count / len(test_results)
                        stats[name]['success_rates'].append(success_rate)
                        print(f"{name}: {passed_count}/{len(test_results)} tests passed in {response_time:.2f}s")
                        # Print error if any test failed
                        for r in test_results:
                            if not r['passed'] and 'error' in r:
                                print(f"{name} failure reason: {r['error'][:500]}...")
                                if "SyntaxError" in r['error']:
                                    print(f"{name} extracted code: {code[:1000]}...")
                    else:
                        save_output(timestamp, run, name, None, None, None, response_time)
                        stats[name]['success_rates'].append(0.0)
                        print(f"{name}: Query failed")
                except Exception as e:
                    save_output(timestamp, run, model_name, None, None, None, float('inf'))
                    stats[model_name]['success_rates'].append(0.0)
                    print(f"{name}: Error - {e}")

    print("\n--- Overall Averages ---")
    for model_name, data in stats.items():
        valid_rts = [rt for rt in data['response_times'] if rt != float('inf')]
        if valid_rts:
            avg_response_time = sum(valid_rts) / len(valid_rts)
            avg_success_rate = sum(data['success_rates']) / len(data['success_rates'])
            print(f"{model_name}: Average Success Rate: {avg_success_rate:.2f}, Average Response Time: {avg_response_time:.2f}s")
        else:
            avg_success_rate = sum(data['success_rates']) / len(data['success_rates']) if data['success_rates'] else 0.0
            print(f"{model_name}: Average Success Rate: {avg_success_rate:.2f}, Average Response Time: N/A (all failed)")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tester.py <tictactoe_py_file>")
        sys.exit(1)

    file_path = sys.argv[1]
    if not os.path.isfile(file_path):
        print(f"File not found: {file_path}")
        sys.exit(1)

    with open(file_path, 'r') as f:
        code = f.read()

    # Replace the if __name__ == "__main__": main() with disabled, and add our test
    code = code.replace('if __name__ == "__main__":\n    main()', 'if False:\n    main()\n\nif True:\n    try:\n        import sys\n        sys.setrecursionlimit(1000)\n        print("Step 1: Creating TicTacToeAI game")\n        game = TicTacToeAI()\n        print("Step 2: Displaying initial board")\n        game.display_board()\n        print("Step 3: Making human move (0,0)")\n        move_result = game.make_move(0, 0, \'X\')\n        if not move_result:\n            print("FAILED: Human move (0,0) failed")\n            sys.exit(1)\n        if game.check_winner(\'X\') or game.is_full():\n            print("Success: Game ended after human move")\n        else:\n            print("Step 4: Getting AI move")\n            ai_move = game.get_AI_move()\n            if isinstance(ai_move, tuple) and len(ai_move) == 2:\n                print(f"AI move: {ai_move}")\n                print("Step 5: Making AI move")\n                ai_move_result = game.make_move(ai_move[0], ai_move[1], \'O\')\n                if not ai_move_result:\n                    print("FAILED: AI move failed")\n                    sys.exit(1)\n                game.display_board()\n                if game.check_winner(\'O\') or game.is_full():\n                    print("Success: Game ended after AI move")\n                else:\n                    print("Step 6: Making second human move (2,2)")\n                    move2_result = game.make_move(2, 2, \'X\')\n                    if not move2_result:\n                        print("FAILED: Second human move (2,2) failed")\n                        sys.exit(1)\n                    if game.check_winner(\'X\') or game.is_full():\n                        print("Success: Game ended after second human move")\n                    else:\n                        print("Step 7: Getting second AI move")\n                        ai_move2 = game.get_AI_move()\n                        if isinstance(ai_move2, tuple) and len(ai_move2) == 2:\n                            print(f"Second AI move: {ai_move2}")\n                            print("Step 8: Making second AI move")\n                            ai_move2_result = game.make_move(ai_move2[0], ai_move2[1], \'O\')\n                            if not ai_move2_result:\n                                print("FAILED: Second AI move failed")\n                                sys.exit(1)\n                            game.display_board()\n                            print("SUCCESS: Game playable - completed all moves")\n                        else:\n                            print(\'FAILED: Invalid second AI move\')\n                            sys.exit(1)\n            else:\n                print(\'FAILED: Invalid first AI move\')\n                sys.exit(1)\n        except Exception as e:\n            print(f\'FAILED: Exception - {e}\')\n            import traceback\n            traceback.print_exc()')

    results = test_implementation(code)
    print("Final results:", results)
