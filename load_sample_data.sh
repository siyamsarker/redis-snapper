#!/bin/bash

# Redis Sample Data Loader
# This script loads sample data into Redis for testing redis-snapper
# Supports multiple data types and configurable parameters

set -e  # Exit on error

# Configuration
REDIS_HOST="${REDIS_HOST:-127.0.0.1}"
REDIS_PORT="${REDIS_PORT:-6379}"
REDIS_PASSWORD="${REDIS_PASSWORD:-}"
REDIS_DB="${REDIS_DB:-0}"
NUM_KEYS="${NUM_KEYS:-50000}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Print colored message
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# Check if redis-cli is available
if ! command -v redis-cli &> /dev/null; then
    print_message "$RED" "Error: redis-cli is not installed or not in PATH"
    print_message "$YELLOW" "Install with: brew install redis (macOS) or apt-get install redis-tools (Ubuntu)"
    exit 1
fi

# Build redis-cli command with optional password
REDIS_CMD="redis-cli -h $REDIS_HOST -p $REDIS_PORT -n $REDIS_DB"
if [ -n "$REDIS_PASSWORD" ]; then
    REDIS_CMD="$REDIS_CMD -a $REDIS_PASSWORD --no-auth-warning"
fi

# Test Redis connection
print_message "$YELLOW" "Testing connection to Redis at $REDIS_HOST:$REDIS_PORT (db=$REDIS_DB)..."
if ! $REDIS_CMD PING > /dev/null 2>&1; then
    print_message "$RED" "Error: Cannot connect to Redis server at $REDIS_HOST:$REDIS_PORT"
    print_message "$YELLOW" "Make sure Redis is running: redis-server or docker run -d -p 6379:6379 redis"
    exit 1
fi
print_message "$GREEN" "✓ Connected to Redis successfully"

# Confirm before loading data
CURRENT_KEYS=$($REDIS_CMD DBSIZE)
print_message "$YELLOW" "Current database has $CURRENT_KEYS keys"
print_message "$YELLOW" "About to load $NUM_KEYS sample keys into Redis"
read -p "Continue? (y/N): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    print_message "$RED" "Aborted"
    exit 0
fi

print_message "$GREEN" "Loading $NUM_KEYS sample keys..."

# Method 1: Using redis-cli --pipe for maximum speed (Redis Mass Insert Protocol)
print_message "$YELLOW" "Using Redis Mass Insert Protocol for fast loading..."

{
    for i in $(seq 1 $NUM_KEYS); do
        # Strings
        echo "SET key$i value$i"
        
        # Add some keys with TTL (every 100th key)
        if [ $((i % 100)) -eq 0 ]; then
            echo "SETEX ttl_key$i 3600 value_with_ttl$i"
        fi
        
        # Add different data types (every 1000th key)
        if [ $((i % 1000)) -eq 0 ]; then
            # List
            echo "RPUSH list$i item1 item2 item3"
            # Set
            echo "SADD set$i member1 member2 member3"
            # Hash
            echo "HSET hash$i field1 value1 field2 value2"
            # Sorted Set
            echo "ZADD zset$i 1 member1 2 member2 3 member3"
        fi
    done
} | $REDIS_CMD --pipe > /dev/null 2>&1

# Verify loading
FINAL_KEYS=$($REDIS_CMD DBSIZE)
print_message "$GREEN" "✓ Successfully loaded data"
print_message "$GREEN" "Final key count: $FINAL_KEYS keys"

# Show sample data
print_message "$YELLOW" "\nSample data:"
print_message "$NC" "String key: $($REDIS_CMD GET key1)"
print_message "$NC" "TTL key exists: $($REDIS_CMD EXISTS ttl_key100)"
if [ $NUM_KEYS -ge 1000 ]; then
    print_message "$NC" "List length: $($REDIS_CMD LLEN list1000)"
    print_message "$NC" "Set size: $($REDIS_CMD SCARD set1000)"
    print_message "$NC" "Hash fields: $($REDIS_CMD HLEN hash1000)"
    print_message "$NC" "Sorted set size: $($REDIS_CMD ZCARD zset1000)"
fi

print_message "$GREEN" "\n✓ Sample data loaded successfully!"
print_message "$YELLOW" "You can now test redis-snapper:"
print_message "$NC" "  Export: python3 migrator.py --export --host $REDIS_HOST --port $REDIS_PORT --db $REDIS_DB"
print_message "$NC" "  Import: python3 migrator.py --import --host $REDIS_HOST --port <target_port> --db $REDIS_DB"
