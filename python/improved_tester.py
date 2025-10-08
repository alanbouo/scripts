#!/usr/bin/env python3
"""
Improved Tic-Tac-Toe Tester

This script tests Tic-Tac-Toe implementations for functionality and correctness.
It can test both local files and code strings, and provides detailed test results.
"""

import os
import sys
import json
import time
import shutil
import tempfile
import subprocess
import logging
from typing import Dict, List, Tuple, Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('tester.log')
    ]
)
logger = logging.getLogger(__name__)

class TicTacToeTester:
    """Tester class for Tic-Tac-Toe game implementations."""
    
    def __init__(self, output_dir: str = 'outputs'):
        """Initialize the tester with output directory."""
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        self.temp_dir = tempfile.mkdtemp(prefix='tictactoe_test_')
        logger.info(f"Temporary directory created at: {self.temp_dir}")
    
    def __del__(self):
        """Clean up temporary directory."""
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
            logger.info(f"Temporary directory {self.temp_dir} removed")
    
    def test_implementation(self, code: str) -> List[Dict]:
        """Test a Tic-Tac-Toe implementation.
        
        Args:
            code: The Python code containing the TicTacToeAI class implementation
            
        Returns:
            List of test results with pass/fail status and details
        """
        results = []
        script_path = os.path.join(self.temp_dir, 'tictactoe_impl.py')
        test_script_path = os.path.join(self.temp_dir, 'test_script.py')
        
        try:
            # Save the implementation code
            with open(script_path, 'w') as f:
                f.write(code)
            
            # Create test script
            test_script = self._create_test_script()
            with open(test_script_path, 'w') as f:
                f.write(test_script)
            
            # Execute the test script
            result = subprocess.run(
                [sys.executable, test_script_path],
                cwd=self.temp_dir,
                capture_output=True,
                text=True,
                timeout=120  # 2 minutes timeout
            )
            
            # Parse results
            if result.returncode == 0:
                try:
                    test_output = json.loads(result.stdout)
                    return test_output
                except json.JSONDecodeError:
                    return [{
                        'test_name': 'Result Parsing',
                        'passed': False,
                        'error': 'Failed to parse test output',
                        'output': result.stdout
                    }]
            else:
                return [{
                    'test_name': 'Test Execution',
                    'passed': False,
                    'error': result.stderr or 'Unknown error',
                    'output': result.stdout
                }]
                
        except subprocess.TimeoutExpired:
            return [{
                'test_name': 'Test Execution',
                'passed': False,
                'error': 'Test execution timed out (120s)'
            }]
        except Exception as e:
            return [{
                'test_name': 'Test Execution',
                'passed': False,
                'error': f'Unexpected error during testing: {str(e)}'
            }]
    
    def _create_test_script(self) -> str:
        """Create the test script that will be executed."""
        return """
import sys
import json
import traceback
from tictactoe_impl import TicTacToeAI

def run_tests():
    results = []
    
    def run_test(name, test_func):
        try:
            passed, message = test_func()
            results.append({
                'test_name': name,
                'passed': passed,
                'message': message,
                'error': None if passed else message
            })
        except Exception as e:
            results.append({
                'test_name': name,
                'passed': False,
                'message': f'Test failed with exception: {str(e)}',
                'error': str(e),
                'traceback': traceback.format_exc()
            })
    
    # Test 1: Game initialization
    def test_initialization():
        game = TicTacToeAI()
        # Check if board is properly initialized
        if not hasattr(game, 'board') or not isinstance(game.board, list) or len(game.board) != 3:
            return False, 'Board not properly initialized'
        return True, 'Game initialized correctly'
    
    # Test 2: Make valid move
    def test_valid_move():
        game = TicTacToeAI()
        if not game.make_move(0, 0, 'X'):
            return False, 'Failed to make valid move'
        if game.board[0][0] != 'X':
            return False, 'Board not updated after move'
        return True, 'Valid move test passed'
    
    # Test 3: Prevent invalid move
    def test_invalid_move():
        game = TicTacToeAI()
        game.make_move(0, 0, 'X')
        if game.make_move(0, 0, 'O'):  # Should fail, cell occupied
            return False, 'Allowed move on occupied cell'
        if game.make_move(-1, 0, 'O') or game.make_move(0, 3, 'O'):  # Out of bounds
            return False, 'Allowed move out of bounds'
        return True, 'Invalid move test passed'
    
    # Test 4: Win detection
    def test_win_condition():
        game = TicTacToeAI()
        # Horizontal win
        game.make_move(0, 0, 'X')
        game.make_move(1, 0, 'O')
        game.make_move(0, 1, 'X')
        game.make_move(1, 1, 'O')
        game.make_move(0, 2, 'X')
        if not game.check_winner('X'):
            return False, 'Failed to detect horizontal win'
            
        game = TicTacToeAI()
        # Vertical win
        game.make_move(0, 0, 'O')
        game.make_move(0, 1, 'X')
        game.make_move(1, 0, 'O')
        game.make_move(1, 1, 'X')
        game.make_move(2, 0, 'O')
        if not game.check_winner('O'):
            return False, 'Failed to detect vertical win'
            
        # Diagonal win
        game = TicTacToeAI()
        game.make_move(0, 0, 'X')
        game.make_move(0, 1, 'O')
        game.make_move(1, 1, 'X')
        game.make_move(0, 2, 'O')
        game.make_move(2, 2, 'X')
        if not game.check_winner('X'):
            return False, 'Failed to detect diagonal win'
            
        return True, 'Win condition tests passed'
    
    # Test 5: Full board detection
    def test_full_board():
        game = TicTacToeAI()
        # Fill the board without a winner
        moves = [
            (0,0,'X'), (0,1,'O'), (0,2,'X'),
            (1,0,'O'), (1,1,'X'), (1,2,'O'),
            (2,0,'O'), (2,1,'X'), (2,2,'O')
        ]
        for row, col, player in moves[:-1]:
            game.make_move(row, col, player)
            if game.is_full():
                return False, 'Board marked as full too early'
        
        # Last move should make the board full
        last_row, last_col, last_player = moves[-1]
        game.make_move(last_row, last_col, last_player)
        if not game.is_full():
            return False, 'Failed to detect full board'
            
        return True, 'Full board detection test passed'
    
    # Run all tests
    tests = [
        ('Game Initialization', test_initialization),
        ('Valid Move', test_valid_move),
        ('Invalid Move', test_invalid_move),
        ('Win Conditions', test_win_condition),
        ('Full Board', test_full_board)
    ]
    
    for name, test_func in tests:
        run_test(name, test_func)
    
    return results

if __name__ == "__main__":
    results = run_tests()
    print(json.dumps(results, indent=2))
"""

def main():
    """Main function to run the tester."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Tic-Tac-Toe implementations')
    parser.add_argument('file', nargs='?', help='Path to Python file with TicTacToeAI implementation')
    parser.add_argument('--code', help='Python code as string (alternative to file)')
    parser.add_argument('--output', default='test_results.json', help='Output file for test results')
    
    args = parser.parse_args()
    
    if not args.file and not args.code:
        parser.print_help()
        print("\nError: Either --file or --code must be specified")
        sys.exit(1)
    
    # Get the code to test
    if args.file:
        try:
            with open(args.file, 'r') as f:
                code = f.read()
        except Exception as e:
            print(f"Error reading file {args.file}: {e}")
            sys.exit(1)
    else:
        code = args.code
    
    # Run the tests
    tester = TicTacToeTester()
    start_time = time.time()
    test_results = tester.test_implementation(code)
    test_time = time.time() - start_time
    
    # Print results
    print(f"\nTest Results ({len(test_results)} tests, {test_time:.2f}s):")
    print("=" * 60)
    
    passed = sum(1 for r in test_results if r.get('passed', False))
    print(f"Passed: {passed}/{len(test_results)}")
    
    # Print detailed results
    for i, result in enumerate(test_results, 1):
        status = "PASS" if result.get('passed', False) else "FAIL"
        print(f"{i}. {result['test_name']}: {status}")
        if not result.get('passed', True):
            if 'message' in result:
                print(f"   - {result['message']}")
            if 'error' in result:
                print(f"   - Error: {result['error']}")
    
    # Save detailed results to file
    results = {
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        'test_time_seconds': round(test_time, 2),
        'tests_run': len(test_results),
        'tests_passed': passed,
        'success_rate': round(passed / len(test_results) * 100, 1) if test_results else 0,
        'detailed_results': test_results
    }
    
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\nDetailed results saved to {args.output}")
    sys.exit(0 if passed == len(test_results) else 1)

if __name__ == "__main__":
    main()
