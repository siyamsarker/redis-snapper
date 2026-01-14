import argparse
import os
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import redis
from redis.exceptions import (
    ConnectionError, 
    TimeoutError, 
    AuthenticationError,
    RedisError
)
from tqdm import tqdm
import json

"""
Redis Snapper - A production-ready Redis migration and backup tool.

This module provides a robust solution for exporting Redis datasets to JSON-based
snapshot files and importing them to other Redis instances. It handles:
- Data type preservation (Strings, Lists, Sets, Hashes, Sorted Sets)
- TTL (Time-To-Live) preservation
- TLS/SSL secure connections
- Large dataset processing via batching and scanning
- dry-run simulations

Usage:
    Run as a script: `python3 migrator.py [options]`
    Import as module: `from migrator import RedisSnapper`
"""

# Configure logging
def setup_logging():
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"redis-snapper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    # Create logger
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.DEBUG)  # Capture all levels
    
    # Clear any existing handlers to avoid duplicate logging
    logger.handlers.clear()
    
    # File handler for detailed logging (DEBUG and above)
    file_handler = logging.FileHandler(log_file, mode='w')  # Ensure fresh log file
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    
    # Console handler for major events and errors only (INFO and ERROR)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)  # Only INFO and above (includes ERROR)
    console_formatter = logging.Formatter('%(message)s')  # Simple format for console
    console_handler.setFormatter(console_formatter)
    
    # Add handlers to logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    # Log initialization to verify setup
    logger.debug("Logging initialized successfully")
    logger.debug(f"Log file created at: {log_file}")
    
    return logger

logger = setup_logging()

class RedisSnapper:
    """Handles the export and import of Redis databases using snapshot files.
    
    Attributes:
        host: Redis host address.
        port: Redis port number.
        db: Redis database index.
        snap_dir: Path object for the snapshot directory.
        dry_run: Boolean indicating if operations should be simulated.
    """

    def __init__(self, host: str = 'localhost', port: int = 6379, password: Optional[str] = None,
                 ssl: bool = False, ssl_ca_certs: Optional[str] = None, ssl_keyfile: Optional[str] = None,
                 ssl_certfile: Optional[str] = None, snap_dir: str = 'snap', dry_run: bool = False,
                 db: int = 0, scan_count: int = 1000, batch_size: int = 1000):
        """Initialize RedisSnapper with connection parameters and configuration.

        Args:
            host: Redis host address (default: 'localhost').
            port: Redis port number (default: 6379).
            password: Redis password for authentication.
            ssl: Enable SSL/TLS for connection.
            ssl_ca_certs: Path to CA certificate for TLS.
            ssl_keyfile: Path to SSL key file.
            ssl_certfile: Path to SSL certificate file.
            snap_dir: Directory to store snapshot files (default: 'snap').
            dry_run: If True, simulate operations without modifying data/files.
            db: Redis database number (0-15).
            scan_count: Number of keys to fetch in each SCAN iteration.
            batch_size: Number of keys to process in each pipeline batch.
        """
        self.host = host
        self.port = port
        self.password = password
        self.ssl = ssl
        self.ssl_ca_certs = ssl_ca_certs
        self.ssl_keyfile = ssl_keyfile
        self.ssl_certfile = ssl_certfile
        self.snap_dir = Path(snap_dir)
        self.dry_run = dry_run
        self.db = db
        self.scan_count = scan_count
        self.batch_size = batch_size
        logger.debug(f"Initialized RedisSnapper with host={host}, port={port}, db={db}, "
                    f"snap_dir={snap_dir}, dry_run={dry_run}, scan_count={scan_count}, batch_size={batch_size}")
        
        # Initialize client in __init__
        try:
            logger.info(f"Connecting to Redis at {self.host}:{self.port} (db={self.db})")
            logger.debug(f"Attempting to establish connection to Redis at {self.host}:{self.port}")
            self.client = redis.Redis(
                host=self.host,
                port=self.port,
                password=self.password,
                db=self.db,
                ssl=self.ssl,
                ssl_ca_certs=self.ssl_ca_certs,
                ssl_keyfile=self.ssl_keyfile,
                ssl_certfile=self.ssl_certfile,
                decode_responses=False,  # Keep binary mode for DUMP/RESTORE
                socket_timeout=5,
                socket_connect_timeout=5
            )
            # Test connection
            self.client.ping()
            logger.info("Successfully connected to Redis server")
            logger.debug("Redis client connection established")
        except AuthenticationError as e:
            logger.error(f"Authentication failed: Invalid password for Redis server")
            logger.debug(f"Authentication error details: {str(e)}")
            raise
        except ConnectionError as e:
            logger.error(f"Failed to connect to Redis server at {self.host}:{self.port}: Connection refused")
            logger.debug(f"Connection error details: {str(e)}")
            raise
        except TimeoutError as e:
            logger.error(f"Connection timeout: Redis server at {self.host}:{self.port} did not respond")
            logger.debug(f"Timeout error details: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Failed to connect to Redis server: {str(e)}")
            logger.debug(f"Connection error details: {str(e)}")
            raise

    def ensure_snap_dir(self) -> None:
        """Ensure snapshot directory exists (skipped in dry run)."""
        if self.dry_run:
            logger.info(f"[DRY RUN] Would ensure snapshot directory at {self.snap_dir}")
            logger.debug(f"[DRY RUN] Skipping directory creation for {self.snap_dir}")
            return
        try:
            logger.debug(f"Creating snapshot directory at {self.snap_dir}")
            self.snap_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Snapshot directory ensured at {self.snap_dir}")
        except PermissionError as e:
            logger.error(f"Permission denied: Cannot create snapshot directory {self.snap_dir}")
            logger.debug(f"Permission error details: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Failed to create snapshot directory {self.snap_dir}: {str(e)}")
            logger.debug(f"Directory creation error details: {str(e)}")
            raise

    def export_snapshot(self) -> None:
        """Export Redis database content to a snapshot file.

        This method:
        1. Scans the Redis database for all keys.
        2. Exports keys in batches using DUMP for data fidelity.
        3. Preserves TTL (expiration) values.
        4. Writes data to a line-delimited JSON file.
        5. Verifies the export completeness.

        Raises:
            PermissionError: If snapshot directory cannot be written to.
            RedisError: If Redis connection or commands fail.
            IOError: If file writing fails.
        """
        snapshot_file = str(self.snap_dir / f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        try:
            self.ensure_snap_dir()
            
            logger.info(f"{'[DRY RUN] Starting' if self.dry_run else 'Starting'} snapshot export to {snapshot_file}")
            logger.debug(f"Exporting to snapshot file: {snapshot_file}")
            
            # Get total keys for progress bar
            logger.debug("Counting total keys in Redis database")
            total_keys = self.client.dbsize()
            assert isinstance(total_keys, int), f"Expected int from dbsize, got {type(total_keys)}"
            logger.info(f"Found {total_keys} keys to export")
            logger.debug(f"Total keys counted: {total_keys}")
            
            if total_keys == 0:
                logger.warning("No keys found in Redis database. Creating empty snapshot.")
                if not self.dry_run:
                    with open(snapshot_file, 'w', encoding='utf-8') as f:
                        pass  # Create empty file
                logger.info(f"{'[DRY RUN] Completed' if self.dry_run else 'Snapshot successfully exported to'} {snapshot_file}")
                return
            
            keys_exported = 0
            keys_batch = []
            
            with tqdm(total=total_keys, desc="Exporting snapshot", unit="keys") as pbar:
                if not self.dry_run:
                    logger.debug(f"Opening snapshot file for writing: {snapshot_file}")
                    with open(snapshot_file, 'w', encoding='utf-8') as f:
                        for key in self.client.scan_iter(count=self.scan_count):
                            keys_batch.append(key)
                            
                            # Process batch when it reaches batch_size
                            if len(keys_batch) >= self.batch_size:
                                self._export_batch(keys_batch, f)
                                keys_exported += len(keys_batch)
                                pbar.update(len(keys_batch))
                                keys_batch = []
                        
                        # Process remaining keys
                        if keys_batch:
                            self._export_batch(keys_batch, f)
                            keys_exported += len(keys_batch)
                            pbar.update(len(keys_batch))
                else:
                    # Dry run: simulate without writing
                    for key in self.client.scan_iter(count=self.scan_count):
                        keys_batch.append(key)
                        
                        if len(keys_batch) >= self.batch_size:
                            if keys_exported % 1000 == 0:
                                logger.debug(f"[DRY RUN] Would export batch of {len(keys_batch)} keys")
                            keys_exported += len(keys_batch)
                            pbar.update(len(keys_batch))
                            keys_batch = []
                    
                    if keys_batch:
                        keys_exported += len(keys_batch)
                        pbar.update(len(keys_batch))
                
                # Verify snapshot
                final_keys = self.client.dbsize()
                if keys_exported == total_keys:
                    logger.debug(f"Verification successful: exported {keys_exported} keys")
                elif keys_exported == final_keys:
                     logger.info(f"Export completed. Keys exported: {keys_exported} (Initial: {total_keys}, Final: {final_keys}). "
                               f"Difference due to active data changes during export.")
                else:
                    # If the exported count is closer to the final count, it's likely due to churn
                    logger.warning(f"Snapshot export finished with count mismatch: exported {keys_exported} keys "
                                 f"(Initial: {total_keys}, Final: {final_keys})")
                    
                    if final_keys < total_keys and keys_exported < total_keys:
                         logger.info("Note: Database size decreased during export, suggesting key expiration or deletion.")
            
            logger.info(f"{'[DRY RUN] Completed' if self.dry_run else 'Snapshot successfully exported to'} {snapshot_file}")
            logger.debug(f"Export operation completed for {snapshot_file}")
            
        except PermissionError as e:
            logger.error(f"Permission denied: Cannot write to snapshot file {snapshot_file}")
            logger.debug(f"Permission error details: {str(e)}")
            raise
        except IOError as e:
            logger.error(f"I/O error during snapshot export: {str(e)}")
            logger.debug(f"I/O error details: {str(e)}")
            raise
        except RedisError as e:
            logger.error(f"Redis error during snapshot export: {str(e)}")
            logger.debug(f"Redis error details: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Error during snapshot export: {str(e)}")
            logger.debug(f"Export error details: {str(e)}")
            raise

    def _export_batch(self, keys_batch: list, file_handle) -> None:
        """Export a batch of keys using a pipeline for performance.

        Uses Redis Pipelining to send multiple commands (TYPE, TTL, DUMP) in a single
        network request, significantly reducing latency for large datasets.

        Args:
            keys_batch: List of keys to process.
            file_handle: Open file handle to write the JSON lines to.
        """
        pipeline = self.client.pipeline()
        
        # Queue commands for all keys in batch
        for key in keys_batch:
            pipeline.type(key)
            pipeline.ttl(key)
            pipeline.dump(key)
        
        # Execute all commands at once
        results = pipeline.execute()
        
        # Process results (type, ttl, dump for each key)
        for i, key in enumerate(keys_batch):
            idx = i * 3
            key_type = results[idx].decode('utf-8') if results[idx] else 'none'
            ttl = results[idx + 1] if isinstance(results[idx + 1], int) else -1
            dump_value = results[idx + 2]
            
            # Serialize data
            entry = {
                'key': key.decode('utf-8') if isinstance(key, bytes) else key,
                'type': key_type,
                'ttl': ttl,
                'value': dump_value.hex() if dump_value else None
            }
            
            json.dump(entry, file_handle)
            file_handle.write('\n')
        
        # Flush to disk periodically
        file_handle.flush()

    def import_snapshot(self, snapshot_file: Optional[str] = None) -> None:
        """Import a snapshot file into the Redis database.

        WARNING: This operation executes FLUSHDB on the target database, removing
        ALL existing data before import.

        The method:
        1. Validates the snapshot file.
        2. Clears the target database.
        3. Reads the snapshot line-by-line.
        4. Restores keys using RESTORE command (preserving TTL and encoding).
        5. Uses pipelining for batch processing.

        Args:
            snapshot_file: Path to specific snapshot file. If None, uses the latest
                          file in snap_dir.

        Raises:
            FileNotFoundError: If snapshot file doesn't exist.
            PermissionError: If snapshot file cannot be read.
            RedisError: If Redis commands fail.
        """
        try:
            if not snapshot_file:
                # Find the latest snapshot
                logger.debug("Searching for latest snapshot file")
                snapshot_files = list(self.snap_dir.glob("snapshot_*.db"))
                if not snapshot_files:
                    logger.error(f"No snapshot files found in {self.snap_dir} directory")
                    raise ValueError(f"No snapshot files found in {self.snap_dir} directory")
                snapshot_file = str(max(snapshot_files, key=lambda x: x.stat().st_mtime))
                logger.debug(f"Selected latest snapshot file: {snapshot_file}")
            
            # Verify file exists and is readable
            if not os.path.exists(snapshot_file):
                logger.error(f"Snapshot file not found: {snapshot_file}")
                raise FileNotFoundError(f"Snapshot file not found: {snapshot_file}")
            
            logger.info(f"{'[DRY RUN] Starting' if self.dry_run else 'Starting'} snapshot import from {snapshot_file}")
            
            # Count total lines for progress bar
            logger.debug(f"Counting total keys in snapshot file: {snapshot_file}")
            try:
                with open(snapshot_file, 'r', encoding='utf-8') as f:
                    total_keys: int = sum(1 for line in f if line.strip())
            except PermissionError as e:
                logger.error(f"Permission denied: Cannot read snapshot file {snapshot_file}")
                logger.debug(f"Permission error details: {str(e)}")
                raise
            except IOError as e:
                logger.error(f"I/O error reading snapshot file: {str(e)}")
                logger.debug(f"I/O error details: {str(e)}")
                raise
                
            logger.info(f"Found {total_keys} keys to import")
            logger.debug(f"Total keys in snapshot: {total_keys}")
            
            if total_keys == 0:
                logger.warning("Snapshot file is empty. No keys to import.")
                return
            
            # Reset existing data (skipped in dry run)
            if not self.dry_run:
                logger.warning("⚠️  Clearing existing Redis data before import (FLUSHDB)")
                logger.debug("Flushing Redis database")
                self.client.flushdb()
            else:
                logger.info("[DRY RUN] Would clear existing Redis data")
                logger.debug("[DRY RUN] Skipping flush of Redis database")
            
            # Import with progress bar
            pipeline = self.client.pipeline()
            keys_imported = 0
            keys_skipped = 0
            batch_count = 0
            
            with tqdm(total=total_keys, desc="Importing snapshot", unit="keys") as pbar:
                logger.debug(f"Opening snapshot file for reading: {snapshot_file}")
                try:
                    with open(snapshot_file, 'r', encoding='utf-8') as f:
                        for line_num, line in enumerate(f, 1):
                            line = line.strip()
                            if not line:
                                continue
                                
                            try:
                                entry = json.loads(line)
                                key = entry.get('key')
                                key_type = entry.get('type', 'string')
                                value = entry.get('value')
                                ttl = entry.get('ttl', -1)
                                
                                if not key:
                                    logger.warning(f"Skipping invalid entry at line {line_num}: missing key")
                                    keys_skipped += 1
                                    pbar.update(1)
                                    continue
                                
                                if batch_count % 1000 == 0:
                                    logger.debug(f"{'[DRY RUN] Would import' if self.dry_run else 'Importing'} "
                                               f"key: {key} (type: {key_type}, ttl: {ttl})")
                                
                                if not self.dry_run:
                                    # Use RESTORE for all types as it preserves the exact data
                                    if value:
                                        try:
                                            # RESTORE key ttl serialized-value [REPLACE]
                                            ttl_ms = max(0, ttl * 1000) if ttl > 0 else 0
                                            pipeline.restore(key, ttl_ms, bytes.fromhex(value), replace=True)
                                        except (ValueError, TypeError) as ve:
                                            logger.warning(f"Skipping key '{key}' at line {line_num}: invalid value format")
                                            logger.debug(f"Value error: {str(ve)}")
                                            keys_skipped += 1
                                            pbar.update(1)
                                            continue
                                    
                                keys_imported += 1
                                batch_count += 1
                                pbar.update(1)
                                
                                # Execute pipeline every batch_size keys
                                if batch_count >= self.batch_size and not self.dry_run:
                                    try:
                                        pipeline.execute()
                                        batch_count = 0
                                    except RedisError as re:
                                        logger.error(f"Redis error executing batch: {str(re)}")
                                        raise
                                        
                            except (ValueError, json.JSONDecodeError) as ve:
                                logger.warning(f"Skipping invalid JSON at line {line_num}")
                                logger.debug(f"JSON decode error: {str(ve)}")
                                keys_skipped += 1
                                pbar.update(1)
                                continue
                    
                    # Execute any remaining commands
                    if not self.dry_run and batch_count > 0:
                        try:
                            pipeline.execute()
                        except RedisError as re:
                            logger.error(f"Redis error executing final batch: {str(re)}")
                            raise
                            
                except PermissionError as e:
                    logger.error(f"Permission denied: Cannot read snapshot file {snapshot_file}")
                    logger.debug(f"Permission error details: {str(e)}")
                    raise
                except IOError as e:
                    logger.error(f"I/O error during snapshot import: {str(e)}")
                    logger.debug(f"I/O error details: {str(e)}")
                    raise
            
            if keys_skipped > 0:
                logger.warning(f"Skipped {keys_skipped} invalid entries during import")
            
            logger.info(f"{'[DRY RUN] Completed' if self.dry_run else 'Snapshot successfully imported from'} {snapshot_file}")
            logger.debug(f"Import operation completed for {snapshot_file}")
            
            # Verify import (only in non-dry-run mode)
            if not self.dry_run:
                imported_keys = self.client.dbsize()
                assert isinstance(imported_keys, int), f"Expected int from dbsize, got {type(imported_keys)}"
                expected_keys = keys_imported
                if imported_keys != expected_keys:
                    logger.warning(f"Import verification warning: database has {imported_keys} keys, "
                                 f"expected {expected_keys} (skipped {keys_skipped} invalid entries)")
                    logger.debug(f"Verification: imported {imported_keys}, expected {expected_keys}")
                else:
                    logger.debug(f"Verification successful: {imported_keys} keys imported")
            
        except FileNotFoundError as e:
            logger.error(f"Snapshot file not found: {str(e)}")
            raise
        except RedisError as e:
            logger.error(f"Redis error during snapshot import: {str(e)}")
            logger.debug(f"Redis error details: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Error during snapshot import: {str(e)}")
            logger.debug(f"Import error details: {str(e)}")
            raise

def main():
    parser = argparse.ArgumentParser(
        description="redis-snapper: Redis Database Snapshot Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Export snapshot:
    python3 migrator.py --export --host localhost --port 6379
  
  Import snapshot:
    python3 migrator.py --import --host localhost --port 6380
  
  Import specific snapshot with TLS:
    python3 migrator.py --import --snapshot-file snap/snapshot_20250113_120000.db \\
      --host secure-redis.example.com --port 6379 --ssl --ssl-ca-certs ca.pem \\
      --password mypassword
        """
    )
    parser.add_argument('--export', action='store_true', help='Export snapshot from source Redis')
    parser.add_argument('--import', dest='import_snap', action='store_true', 
                       help='Import snapshot to target Redis')
    parser.add_argument('--snapshot-file', type=str, help='Specific snapshot file to import')
    parser.add_argument('--host', default=os.getenv('REDIS_HOST', 'localhost'), 
                       help='Redis host (default: localhost or REDIS_HOST env var)')
    parser.add_argument('--port', type=int, default=int(os.getenv('REDIS_PORT', '6379')), 
                       help='Redis port (default: 6379 or REDIS_PORT env var)')
    parser.add_argument('--password', type=str, default=os.getenv('REDIS_PASSWORD'), 
                       help='Redis password (if required, or REDIS_PASSWORD env var)')
    parser.add_argument('--db', type=int, default=int(os.getenv('REDIS_DB', '0')), 
                       help='Redis database number (default: 0 or REDIS_DB env var)')
    parser.add_argument('--ssl', action='store_true', 
                       default=os.getenv('REDIS_SSL', '').lower() in ('true', '1', 'yes'),
                       help='Enable SSL/TLS for Redis connection')
    parser.add_argument('--ssl-ca-certs', type=str, default=os.getenv('REDIS_SSL_CA_CERTS'),
                       help='Path to CA certificate for TLS')
    parser.add_argument('--ssl-keyfile', type=str, default=os.getenv('REDIS_SSL_KEYFILE'),
                       help='Path to SSL key file')
    parser.add_argument('--ssl-certfile', type=str, default=os.getenv('REDIS_SSL_CERTFILE'),
                       help='Path to SSL certificate file')
    parser.add_argument('--snap-dir', default='snap', 
                       help='Snapshot storage directory (default: snap)')
    parser.add_argument('--dry-run', action='store_true', 
                       help='Run in dry run mode (simulate operations without changes)')
    parser.add_argument('--scan-count', type=int, default=1000,
                       help='Number of keys to fetch per SCAN iteration (default: 1000)')
    parser.add_argument('--batch-size', type=int, default=1000,
                       help='Number of keys to process per pipeline batch (default: 1000)')
    
    args = parser.parse_args()
    
    # Validate arguments
    if not args.export and not args.import_snap:
        logger.error("Error: Either --export or --import must be specified")
        parser.print_help()
        sys.exit(1)
    
    if args.export and args.import_snap:
        logger.error("Error: Cannot specify both --export and --import")
        parser.print_help()
        sys.exit(1)
    
    if args.scan_count <= 0:
        logger.error("Error: --scan-count must be a positive integer")
        sys.exit(1)
    
    if args.batch_size <= 0:
        logger.error("Error: --batch-size must be a positive integer")
        sys.exit(1)
    
    logger.debug(f"Parsed arguments: {vars(args)}")
    
    try:
        snapper = RedisSnapper(
            host=args.host,
            port=args.port,
            password=args.password,
            db=args.db,
            ssl=args.ssl,
            ssl_ca_certs=args.ssl_ca_certs,
            ssl_keyfile=args.ssl_keyfile,
            ssl_certfile=args.ssl_certfile,
            snap_dir=args.snap_dir,
            dry_run=args.dry_run,
            scan_count=args.scan_count,
            batch_size=args.batch_size
        )
        
        if args.export:
            snapper.export_snapshot()
        elif args.import_snap:
            snapper.import_snapshot(args.snapshot_file)
            
    except (ConnectionError, AuthenticationError, TimeoutError) as e:
        logger.error(f"Redis connection failed: {str(e)}")
        sys.exit(1)
    except (PermissionError, IOError) as e:
        logger.error(f"File operation failed: {str(e)}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Operation failed: {str(e)}")
        logger.debug(f"Main operation error details: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    main()