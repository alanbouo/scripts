import time
import subprocess
import sys
import json
import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
load_dotenv()
OPENAI_KEY = os.getenv('OPENAI_KEY')
xAI_KEY = os.getenv('xAI_KEY')
TEST_CASES = [
    {
        "mode": "encrypt",
        "input_file": "sample1.txt",
        "output_file": "output1.txt",
        "shift": 3,
        "expected_output": "Khoor, Zruog!",
        "description": "Encrypt 'Hello, World!' with shift 3"
    },
    {
        "mode": "decrypt",
        "input_file": "sample_encrypted.txt",
        "output_file": "output2.txt",
        "shift": 3,
        "expected_output": "Hello, World!",
        "description": "Decrypt encrypted text with shift 3"
    },
]

SAMPLE_FILES = [
    ("sample1.txt", "Hello, World!"),
    ("sample_encrypted.txt", "Khoor, Zruog!"),
    ("sample2.txt", "ABCxyz123!@#"),
    ("sample3.txt", ""),
]

PROMPT = """
Create a Python script that encrypts and decrypts a text file using a basic Caesar cipher with a user-provided shift value (1-25). The script should use command-line arguments: mode ('encrypt' or 'decrypt'), input file path, output file path, shift value. Handle uppercase/lowercase letters and leave non-alphabetic characters unchanged. Include error handling for invalid inputs.

Functionality:
- Read from input file, write to output file.
- Caesar cipher: shift letters by n positions, wrap around.
- Preserve case and non-letters.
- Validate shift: 1-25, else exit with error.
- Validate mode: 'encrypt' or 'decrypt', else exit with error.
- Handle file errors.

Example: python caesar.py encrypt input.txt output.txt 3
"""

def extract_code_from_response(response):
    import re
    code_pattern = r'```python\n(.*?)```'
    match = re.search(code_pattern, response, re.DOTALL)
    if match:
        return match.group(1).strip()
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
        if "responses" in base_url or model_param == "gpt-5":
            # For GPT-5, use responses.create
            data = {
                "model": model_param,
                "input": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_text",
                                "text": prompt
                            }
                        ]
                    }
                ],
                "reasoning": {"effort": "low"}
            }
            api_endpoint = "/responses"
        else:
            # For GPT-4, use chat/completions
            data = {
                "model": model_param,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1000
            }
            api_endpoint = "/chat/completions"

        response = requests.post(base_url + api_endpoint, json=data, headers=headers, timeout=60)
        response.raise_for_status()
        end_time = time.time()

        if "responses" in api_endpoint:
            payload = response.json()
            text_chunks = []
            for item in payload.get("output", []):
                for content in item.get("content", []):
                    if content.get("type") == "output_text":
                        text_obj = content.get("text")
                        if isinstance(text_obj, dict):
                            text_chunks.append(text_obj.get("value", ""))
                        elif isinstance(text_obj, str):
                            text_chunks.append(text_obj)
            if not text_chunks:
                raw_text = payload.get("output_text")
                if isinstance(raw_text, list):
                    text_chunks.extend(raw_text)
                elif isinstance(raw_text, str):
                    text_chunks.append(raw_text)
            result = "\n".join(chunk for chunk in text_chunks if chunk)
            if not result:
                raise ValueError("No textual content returned in response")
        else:
            payload = response.json()
            result = payload["choices"][0]["message"]["content"]

        return name, result, end_time - start_time
    except Exception as e:
        print(f"{name}: request failed - {e}")
        if hasattr(e, "response") and e.response is not None:
            try:
                print(f"{name}: response body - {e.response.text}")
            except Exception:
                pass
        return name, None, float('inf')

def test_implementation(code, test_cases, sample_files):
    # Create sample input files in a temp dir
    import tempfile
    temp_dir = tempfile.mkdtemp()

    # Write sample files
    for fname, content in sample_files:
        with open(os.path.join(temp_dir, fname), 'w') as f:
            f.write(content)

    results = []
    for i, tc in enumerate(test_cases):
        input_path = os.path.join(temp_dir, tc["input_file"])
        output_path = os.path.join(temp_dir, tc["output_file"])
        mode = tc["mode"]
        shift = tc["shift"]

        # Write code to temp py file
        script_path = os.path.join(temp_dir, f"script{i}.py")
        with open(script_path, 'w') as f:
            f.write(code)

        # Run the script
        cmd = [sys.executable, script_path, mode, input_path, output_path, str(shift)]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, cwd=temp_dir)

        # Check output
        if result.returncode == 0 and os.path.exists(output_path):
            with open(output_path, 'r') as f:
                output_content = f.read().strip()
            passed = output_content == tc["expected_output"]
        else:
            output_content = ""
            passed = False

        results.append({
            'test_case': i,
            'passed': passed,
            'expected': tc["expected_output"],
            'got': output_content,
            'stderr': result.stderr,
            'description': tc["description"]
        })

    # Cleanup temp dir
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)

    return results

def save_output(timestamp, run_num, name, response, code, test_results, response_time):
    os.makedirs('../outputs', exist_ok=True)
    suffix = f"{timestamp}_run{run_num}"
    if response:
        with open(f'../outputs/{name}_response_{suffix}.txt', 'w') as f:
            f.write(response)
    if code:
        with open(f'../outputs/{name}_code_{suffix}.py', 'w') as f:
            f.write(code)
    data = {
        'timestamp': timestamp,
        'run_number': run_num,
        'response_time': response_time,
        'test_results': test_results if isinstance(test_results, list) else str(test_results)
    }
    with open(f'../outputs/{name}_summary_{suffix}.json', 'w') as f:
        json.dump(data, f, indent=2)

def main(num_runs=1):
    models = [
        ("GPT-5", OPENAI_KEY, "https://api.openai.com/v1", "gpt-5"),
        ("Grok", xAI_KEY, "https://api.x.ai/v1", "grok-4-fast-non-reasoning")
    ]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # To collect statistics
    stats = {model[0]: {'response_times': [], 'success_rates': []} for model in models}

    for run in range(1, num_runs + 1):
        print(f"\n--- Caesar Test Run {run} at {timestamp} ---")

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {executor.submit(run_llm_query, model, PROMPT): model[0] for model in models}
            for future in as_completed(futures):
                model_name = futures[future]
                try:
                    name, response, response_time = future.result()
                    stats[name]['response_times'].append(response_time)
                    if response:
                        code = extract_code_from_response(response)
                        test_results = test_implementation(code, TEST_CASES, SAMPLE_FILES)
                        save_output(timestamp, run, name, response, code, test_results, response_time)
                        passed_count = sum(1 for r in test_results if r['passed'])
                        success_rate = passed_count / len(TEST_CASES)
                        stats[name]['success_rates'].append(success_rate)
                        print(f"{name}: {passed_count}/{len(TEST_CASES)} tests passed in {response_time:.2f}s")
                    else:
                        save_output(timestamp, run, name, None, None, None, response_time)
                        stats[name]['success_rates'].append(0.0)
                        print(f"{name}: Query failed")
                except Exception as e:
                    save_output(timestamp, run, model_name, None, None, None, float('inf'))
                    stats[model_name]['success_rates'].append(0.0)
                    print(f"{name}: Error - {e}")

    # Compute and print averages
    print("\n--- Overall Averages ---")
    for model_name, data in stats.items():
        if data['response_times']:
            avg_response_time = sum(rt for rt in data['response_times'] if rt != float('inf')) / len([rt for rt in data['response_times'] if rt != float('inf')])
            avg_success_rate = sum(data['success_rates']) / len(data['success_rates'])
            print(f"{model_name}: Average Success Rate: {avg_success_rate:.2f}, Average Response Time: {avg_response_time:.2f}s")
        else:
            print(f"{model_name}: No successful runs")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='Test Caesar cipher implementations from different LLMs')
    parser.add_argument('--runs', type=int, default=1, help='Number of test runs to perform')
    args = parser.parse_args()
    main(args.runs)
