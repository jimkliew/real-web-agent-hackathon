#!/bin/bash
# Monitor benchmark progress
echo "Monitoring benchmark submission_with_handlers_v1.log..."
echo ""

while true; do
    clear
    echo "==================================================================="
    echo "BENCHMARK PROGRESS MONITOR"
    echo "==================================================================="
    echo ""
    
    # Count tasks completed
    TASKS_COMPLETED=$(grep -c "Task Results" submission_with_handlers_v1.log 2>/dev/null || echo "0")
    TASKS_PASSED=$(grep -c "✅ Task Passed" submission_with_handlers_v1.log 2>/dev/null || echo "0")
    TASKS_FAILED=$(grep -c "❌ Task Failed" submission_with_handlers_v1.log 2>/dev/null || echo "0")
    
    echo "Tasks Completed: $TASKS_COMPLETED / 14"
    echo "Tasks Passed: $TASKS_PASSED"
    echo "Tasks Failed: $TASKS_FAILED"
    echo ""
    
    # Show recent activity
    echo "Recent Activity:"
    echo "-------------------------------------------------------------------"
    tail -30 submission_with_handlers_v1.log | grep -E "Task Results|Goal:|STEP|Handler|Success rate" || echo "Waiting for output..."
    echo "==================================================================="
    echo "Press Ctrl+C to stop monitoring"
    
    sleep 10
done
