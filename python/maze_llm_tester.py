import time
import ast
import subprocess
import sys
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

OPENAI_KEY = os.getenv('OPENAI_KEY')
xAI_KEY = os.getenv('xAI_KEY')
# Define the maze for testing
MAZE = [
    [0, 1, 0, 0, 0],
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 1, 1, 1, 0],
    [0, 0, 0, 0, 0]
]

TEST_CASES = [
    {
        "maze": MAZE,
        "expected": [(0,0), (1,0), (2,0), (2,1), (2,2), (2,3), (2,4), (3,4), (4,4)],
        "description": "Original maze with path"
    },
    {
        "maze": [
            [0, 1, 0, 0, 0],
            [0, 1, 0, 1, 0],
            [0, 0, 0, 0, 0],
            [0, 1, 1, 1, 0],
            [0, 0, 0, 0, 1]  # Blocked end
        ],
        "expected": None,
        "description": "Maze with no path"
    },
    {
        "maze": [[0]],
        "expected": [(0,0)],
        "description": "Single cell maze"
    },
    {
        "maze": [
            [0, 0],
            [0, 1]  # Start on wall
        ],
        "expected": None,
        "description": "Invalid start on wall"
    },
    {
        "maze": [],  # Empty maze
        "expected": None,
        "description": "Empty maze"
    }
]

PROMPT = """
Implement a Python function named 'find_shortest_path' that takes a 2D list 'maze' (0 for open, 1 for wall) and finds the shortest path from (0,0) to (4,4) using BFS. Return the path as a list of (row, col) tuples or None if no path exists.

Function signature: def find_shortest_path(maze):

Use collections.deque for the queue. The maze is 5x5.

Example maze:
maze = [
    [0, 1, 0, 0, 0],
    [0, 1, 0, 1, 0],
    [0, 0, 0, 0, 0],
    [0, 1, 1, 1, 0],
    [0, 0, 0, 0, 0]
]

Expected path: [(0,0), (1,0), (2,0), (2,1), (2,2), (2,3), (2,4), (3,4), (4,4)]
"""

def extract_code_from_response(response):
    # Extract code from LLM response, assuming it might be in ```python code ```
    import re
    code_pattern = r'```python\n(.*?)```'
    match = re.search(code_pattern, response, re.DOTALL)
    if match:
        return match.group(1).strip()
    else:
        # Fallback to whole response
        return response.strip()

def run_llm_query(model_config, prompt):
    name, api_key, base_url, model_param = model_config
    # Placeholder for API call
    # Use requests to query the model
    import requests
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    data = {
        "model": model_param,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 500
    }
    start_time = time.time()
    try:
        response = requests.post(base_url + "/chat/completions", json=data, headers=headers, timeout=60)
        response.raise_for_status()
        end_time = time.time()
        result = response.json()["choices"][0]["message"]["content"]
        return name, result, end_time - start_time
    except Exception as e:
        print(f"Error querying {name}: {e}")
        return name, None, float('inf')

def test_implementation(code, test_cases):
    # Write code to a temp file and run it
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(code)
        f.write("\n\n# Test runs\n")
        f.write(f"TEST_MAZES = {test_cases}\n")
        f.write("""
from collections import deque

def run_tests():
    results = []
    for i, tc in enumerate(TEST_MAZES):
        path = find_shortest_path(tc['maze'])
        passed = (path == tc['expected'])
        results.append({
            'test_case': i,
            'passed': passed,
            'result_path': path,
            'expected': tc['expected'],
            'description': tc['description']
        })
    return results

if __name__ == "__main__":
    print(run_tests())
""")
        temp_path = f.name

    try:
        result = subprocess.run([sys.executable, temp_path], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            # Parse the output
            output = result.stdout.strip()
            # Assuming the output is a list of dicts
            try:
                results = eval(output)
                return results
            except:
                return [{"error": "Failed to parse output", "output": output}]
        else:
            return [{"error": "Code execution failed", "stderr": result.stderr, "stdout": result.stdout}]
    except subprocess.TimeoutExpired:
        return [{"error": "Execution timed out"}]
    finally:
        os.unlink(temp_path)

def time_code_execution(code, test_cases):
    # Measure time for execution on test cases
    start = time.time()
    results = test_implementation(code, test_cases)
    end = time.time()
    return results, end - start

def save_output(run_num, name, response, code, test_results, response_time, exec_time):
    # Save response, code, and results to files with run number suffix
    os.makedirs('outputs', exist_ok=True)
    suffix = f"_run{run_num}"
    if response:
        with open(f'outputs/{name}_response{suffix}.txt', 'w') as f:
            f.write(response)
    if code:
        with open(f'outputs/{name}_code{suffix}.py', 'w') as f:
            f.write(code)
    data = {
        'run_number': run_num,
        'response_time': response_time,
        'execution_time': exec_time,
        'test_results': test_results if isinstance(test_results, list) else str(test_results)
    }
    with open(f'outputs/{name}_summary{suffix}.json', 'w') as f:
        json.dump(data, f, indent=2)

def main(num_runs=1):
    # Configuration for two models: (name, api_key, base_url, model_param)
    models = [
        ("GPT-5", OPENAI_KEY, "https://api.openai.com/v1", "gpt-5"),
        ("Grok", xAI_KEY, "https://api.x.ai/v1", "grok-4-fast-non-reasoning")
    ]

    for run in range(1, num_runs + 1):
        print(f"\n--- Run {run} ---")

        results = {}
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {executor.submit(run_llm_query, model, PROMPT): model[0] for model in models}
            for future in as_completed(futures):
                model_name = futures[future]
                try:
                    name, response, response_time = future.result()
                    print(f"Got response from {name} in {response_time:.2f}s")
                    if response:
                        code = extract_code_from_response(response)
                        print(f"Extracted code for {name}: {code[:200]}...")
                        test_results, exec_time = time_code_execution(code, TEST_CASES)

                        # Save outputs with run number
                        save_output(run, name, response, code, test_results, response_time, exec_time)

                        results[name] = {
                            "response_time": response_time,
                            "test_results": test_results,
                            "execution_time": exec_time
                        }
                    else:
                        results[name] = {"error": "Query failed"}
                        save_output(run, name, None, None, None, response_time, float('inf'))
                except Exception as e:
                    results[model_name] = {"error": str(e)}
                    save_output(run, model_name, None, None, None, float('inf'), float('inf'))

        print("\nComparison for Run {run}:")
        for model, data in results.items():
            print(f"{model}:")
            if 'error' in data:
                print(f"  Error: {data['error']}")
            else:
                print(f"  Response time: {data['response_time']:.2f}s")
                print(f"  Execution time: {data['execution_time']:.2f}s")
                print(f"  Tests passed: {sum(1 for t in data['test_results'] if 'passed' in t and t['passed'])}/{len(data['test_results'])}")

if __name__ == "__main__":
    num_runs = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    main(num_runs)
