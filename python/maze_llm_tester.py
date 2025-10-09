import time
import ast
import subprocess
import sys
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
load_dotenv()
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
    import requests
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    start_time = time.time()
    
    try:
        if name == "Grok":
            # xAI Grok API format
            data = {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ],
                "model": model_param,
                "temperature": 0.7,
                "max_tokens": 1000
            }
            response = requests.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json=data,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()["choices"][0]["message"]["content"]
            
        else:  # OpenAI API
            data = {
                "model": "gpt-4",  # Using GPT-4 instead of GPT-5
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 1000,
                "temperature": 0.7
            }
            response = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=data,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()["choices"][0]["message"]["content"]
            
        end_time = time.time()
        return name, result, end_time - start_time
        
    except requests.exceptions.HTTPError as http_err:
        error_msg = f"HTTP error occurred: {http_err}"
        if hasattr(http_err, 'response') and http_err.response is not None:
            try:
                error_data = http_err.response.json()
                error_msg = f"{http_err.response.status_code} {http_err.response.reason}: {error_data}"
            except:
                error_msg = f"{http_err.response.status_code} {http_err.response.reason}"
        print(f"Error querying {name}: {error_msg}")
        return name, None, float('inf')
        
    except Exception as e:
        print(f"Error querying {name}: {str(e)}")
        return name, None, float('inf')

def test_implementation(code, test_cases):
    # Write code to a temp file and run it
    import tempfile
    import os
    import json
    import traceback

    # Create a complete test script
    test_script = f"""
import sys
import json
from collections import deque

# Add the generated code
{code}

# Test cases
TEST_MAZES = {test_cases}

def run_tests():
    results = []
    for i, tc in enumerate(TEST_MAZES):
        try:
            path = find_shortest_path(tc['maze'])
            passed = (path == tc['expected'])
            results.append({{
                'test_case': i,
                'passed': passed,
                'result_path': path,
                'expected': tc['expected'],
                'description': tc['description']
            }})
        except Exception as e:
            results.append({{
                'test_case': i,
                'passed': False,
                'error': str(e),
                'description': tc['description']
            }})
    return results

if __name__ == "__main__":
    try:
        results = run_tests()
        print(json.dumps(results, indent=2))
    except Exception as e:
        print(json.dumps([{{"error": str(e), "traceback": traceback.format_exc()}}]))
"""

    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(test_script)
        temp_path = f.name
    output = None
    try:
        result = subprocess.run(
            [sys.executable, temp_path],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            output = result.stdout.strip()
            if not output:
                return [{"error": "No output from test script"}]
            
            # Try to extract JSON from output (it might have extra print statements)
            # Look for the JSON array starting with [ and containing "test_case"
            try:
                # First try to parse the entire output as JSON
                return json.loads(output)
            except json.JSONDecodeError:
                # If that fails, try to find JSON in the output
                # Look for lines that start with [ and contain test_case
                lines = output.split('\n')
                for i, line in enumerate(lines):
                    if line.strip().startswith('[') and 'test_case' in output[output.index(line):]:
                        # Found potential JSON, try to parse from this line onwards
                        json_str = '\n'.join(lines[i:])
                        try:
                            return json.loads(json_str)
                        except json.JSONDecodeError:
                            continue
                
                # If we still can't parse, return error with the output
                return [{
                    "error": "Failed to parse test results",
                    "output": output[:500],  # Limit output length
                    "stderr": result.stderr,
                    "hint": "The code may have extra print statements interfering with JSON output"
                }]
        else:
            return [{
                "error": f"Test script failed with return code {result.returncode}",
                "stderr": result.stderr,
                "stdout": result.stdout
            }]
    except Exception as e:
        return [{
            "error": f"Unexpected error: {str(e)}",
            "output": output,
            "exception_type": type(e).__name__,
            "traceback": traceback.format_exc()
        }]
    except subprocess.TimeoutExpired:
        return [{"error": "Execution timed out after 10 seconds"}]
    except Exception as e:
        return [{"error": f"Unexpected error: {str(e)}"}]
    finally:
        try:
            os.unlink(temp_path)
        except:
            pass

def time_code_execution(code, test_cases):
    # Measure time for execution on test cases
    start = time.time()
    results = test_implementation(code, test_cases)
    end = time.time()
    return results, end - start

def save_output(run_num, name, response, code, test_results, response_time, exec_time):
    # Save response, code, and results to files with timestamp and run number
    os.makedirs('outputs', exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    suffix = f"_{timestamp}_run{run_num}"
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
        'test_results': test_results
    }
    with open(f'outputs/{name}_summary{suffix}.json', 'w') as f:
        json.dump(data, f, indent=2)

def print_test_result(test, verbose=False):
    # Safely get description with a default value if not present
    description = test.get('description', 'Unknown test')
    
    if 'error' in test:
        if verbose:
            return f"❌ {description}: {test['error']}"
        return f"❌ {description}"
    elif test.get('passed', False):
        return f"✅ {description}"
    elif 'result_path' in test and 'expected' in test:
        if verbose:
            return f"❌ {description}: Failed\n    Expected: {test['expected']}\n    Got: {test['result_path']}"
        return f"❌ {description}"
    else:
        if verbose:
            return f"❌ {description}: Unexpected test result format - {json.dumps(test, indent=2)}"
        return f"❌ {description}: Unexpected format"

def main(num_runs=1):
    print(f"Running {num_runs} test run{'s' if num_runs > 1 else ''}...\n")
    
    # Disable all prints during test execution
    import builtins
    original_print = builtins.print
    
    def silent_print(*args, **kwargs):
        pass
    
    # List to store all results
    all_results = []
    
    # Configuration for two models: (name, api_key, base_url, model_param)
    models = [
        ("GPT-4", OPENAI_KEY, "https://api.openai.com/v1", "gpt-4"),
        ("Grok", xAI_KEY, "https://api.x.ai/v1", "grok-4-fast-non-reasoning")
    ]

    for run in range(1, num_runs + 1):
        print(f"\n{'='*60}\n--- Run {run} of {num_runs} ---\n{'='*60}")

        results = {}
        with ThreadPoolExecutor(max_workers=2) as executor:
            print("Submitting API requests...")
            futures = {executor.submit(run_llm_query, model, PROMPT): model[0] for model in models}
            print(f"Submitted {len(futures)} API requests")
            
            for future in as_completed(futures):
                model_name = futures[future]
                print(f"\nProcessing response from {model_name}...")
                try:
                    name, response, response_time = future.result()
                    print(f"\n{'-'*20} {name} {'-'*20}")
                    print(f"Response time: {response_time:.2f}s")
                    
                    run_result = {
                        'model': name,
                        'run': run,
                        'response_time': response_time,
                        'error': None,
                        'test_results': None,
                        'execution_time': None,
                        'status': 'error'
                    }
                    
                    if response is None:
                        error_msg = f"No response received from {name}"
                        run_result['error'] = error_msg
                        results[name] = run_result
                        all_results.append(run_result)
                        continue
                        
                    try:
                        code = extract_code_from_response(response)
                        if not code:
                            raise ValueError("No code found in the response")
                        
                        # Suppress prints during test execution
                        builtins.print = silent_print
                        test_results, exec_time = time_code_execution(code, TEST_CASES)
                        builtins.print = original_print
                        
                        if not test_results:
                            raise ValueError("No test results returned")
                        
                        # Save outputs with run number
                        save_output(run, name, response, code, test_results, response_time, exec_time)

                        # Calculate pass/fail stats
                        passed = sum(1 for t in test_results if t.get('passed', False))
                        total = len(test_results)
                        
                        run_result.update({
                            'test_results': test_results,
                            'execution_time': exec_time,
                            'status': 'completed',
                            'passed': passed,
                            'total': total,
                            'success_rate': (passed / total) * 100 if total > 0 else 0
                        })
                        
                        results[name] = run_result
                        all_results.append(run_result)
                        
                    except Exception as e:
                        builtins.print = original_print
                        error_msg = f"Error processing {name} response: {str(e)}"
                        run_result['error'] = error_msg
                        results[name] = run_result
                        all_results.append(run_result)
                        
                except Exception as e:
                    builtins.print = original_print
                    error_msg = f"Error with {model_name}: {str(e)}"
                    run_result = {
                        'model': model_name,
                        'run': run,
                        'error': error_msg,
                        'status': 'error'
                    }
                    results[model_name] = run_result
                    all_results.append(run_result)

def print_summary(all_results):
    if not all_results:
        print("\nNo test results to display!")
        print("Check if the API calls are working and returning valid responses.")
        return
        
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    # Group results by model
    from collections import defaultdict
    model_results = defaultdict(list)
    
    for result in all_results:
        if isinstance(result, dict) and 'model' in result:
            model_results[result['model']].append(result)
    
    if not model_results:
        print("\nNo valid model results found!")
        print("Check if the API calls are returning the expected format.")
        return
    
    # Print results for each model
    for model, runs in model_results.items():
        print(f"\n{model}:")
        print("-" * (len(model) + 1))
        
        successful_runs = [r for r in runs if r.get('status') == 'completed']
        error_runs = [r for r in runs if r.get('status') == 'error']
        
        if successful_runs:
            avg_response_time = sum(float(r.get('response_time', 0)) for r in successful_runs) / len(successful_runs)
            avg_exec_time = sum(float(r.get('execution_time', 0)) for r in successful_runs) / len(successful_runs)
            
            # Calculate success rate if test results are available
            success_rates = []
            for run in successful_runs:
                if 'test_results' in run and run['test_results']:
                    passed = sum(1 for t in run['test_results'] if t.get('passed', False))
                    total = len(run['test_results'])
                    if total > 0:
                        success_rates.append((passed / total) * 100)
            
            avg_success_rate = sum(success_rates) / len(success_rates) if success_rates else 0
            
            print(f"  Successful runs: {len(successful_runs)}/{len(runs)}")
            print(f"  Avg. response time: {avg_response_time:.2f} seconds")
            print(f"  Avg. execution time: {avg_exec_time:.4f} seconds")
            if success_rates:
                print(f"  Avg. success rate: {avg_success_rate:.1f}%")
            
            # Show test case results from the last successful run
            if successful_runs and 'test_results' in successful_runs[-1]:
                last_run = successful_runs[-1]
                print("\n  Test results from last run:")
                for test in last_run['test_results']:
                    print(f"    {print_test_result(test, verbose=True)}")
        
        if error_runs:
            print(f"\n  Errors in {len(error_runs)} run{'s' if len(error_runs) > 1 else ''}:")
            for i, run in enumerate(error_runs, 1):
                print(f"    Run {run.get('run', '?')}: {run.get('error', 'Unknown error')}")
    
    print("\n" + "="*60)

# Global print function handling
import builtins
original_print = builtins.print

def silent_print(*args, **kwargs):
    pass

if __name__ == "__main__":
    try:
        import argparse
        parser = argparse.ArgumentParser(description='Test maze solver implementations from different LLMs')
        parser.add_argument('--runs', type=int, default=1, help='Number of test runs to perform')
        args = parser.parse_args()
        
        # Run the tests and collect results
        all_results = []
        for run_num in range(1, args.runs + 1):
            print(f"\n{'='*60}\n--- Run {run_num} of {args.runs} ---\n{'='*60}")
            
            # Configuration for models
            models = [
                ("GPT-4", OPENAI_KEY, "https://api.openai.com/v1", "gpt-4"),
                ("Grok", xAI_KEY, "https://api.x.ai/v1", "grok-4-fast-non-reasoning")
            ]
            
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = {executor.submit(run_llm_query, model, PROMPT): model[0] for model in models}
                
                for future in as_completed(futures):
                    model_name = futures[future]
                    try:
                        name, response, response_time = future.result()
                        run_result = {
                            'model': name,
                            'run': run_num,
                            'response_time': response_time,
                            'error': None,
                            'test_results': None,
                            'execution_time': None,
                            'status': 'error'
                        }
                        
                        if response is None:
                            error_msg = f"No response received from {name}"
                            run_result['error'] = error_msg
                            all_results.append(run_result)
                            continue
                            
                        try:
                            code = extract_code_from_response(response)
                            if not code:
                                raise ValueError("No code found in the response")
                            
                            # Suppress prints during test execution
                            builtins.print = silent_print
                            try:
                                test_results, exec_time = time_code_execution(code, TEST_CASES)
                            finally:
                                builtins.print = original_print
                            
                            if not test_results:
                                raise ValueError("No test results returned")
                            
                            # Save outputs with run number
                            save_output(run_num, name, response, code, test_results, response_time, exec_time)

                            # Calculate pass/fail stats
                            passed = sum(1 for t in test_results if t.get('passed', False))
                            total = len(test_results)
                            
                            run_result.update({
                                'test_results': test_results,
                                'execution_time': exec_time,
                                'status': 'completed',
                                'passed': passed,
                                'total': total,
                                'success_rate': (passed / total) * 100 if total > 0 else 0
                            })
                            
                            # Print results for this model
                            print(f"\n{name} - Run {run_num}")
                            print(f"  Response time: {response_time:.2f}s")
                            print(f"  Tests passed: {passed}/{total} ({(passed/total)*100:.1f}%)")
                            print(f"  Test results:")
                            for test in test_results:
                                print(f"    {print_test_result(test, verbose=False)}")
                            
                        except Exception as e:
                            builtins.print = original_print
                            error_msg = f"Error processing {name} response: {str(e)}"
                            run_result['error'] = error_msg
                            print(f"\n{name} - Run {run_num}")
                            print(f"  Response time: {response_time:.2f}s")
                            print(f"  ❌ Error: {error_msg}")
                        
                        all_results.append(run_result)
                        
                    except Exception as e:
                        builtins.print = original_print
                        error_msg = f"Error with {model_name}: {str(e)}"
                        all_results.append({
                            'model': model_name,
                            'run': run_num,
                            'error': error_msg,
                            'status': 'error'
                        })
        
        # Print the summary with all results
        print_summary(all_results)
        
    except Exception as e:
        import traceback
        print("\n" + "="*60)
        print("An error occurred:")
        print("-"*60)
        traceback.print_exc()
        print("="*60 + "\n")
