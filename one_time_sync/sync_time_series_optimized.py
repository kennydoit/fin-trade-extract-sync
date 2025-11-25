import multiprocessing
def sync_part_table_worker(part_index, batch_size):
	import snowflake.connector, psycopg2, csv, tempfile, os, time
	# Calculate symbol_id range for this part table
	start_id = (part_index - 1) * 25
	end_id = part_index * 25 - 1
	part_table = f"raw.time_series_daily_adjusted_sync_part_{part_index}"
	sf_conn = get_snowflake_connection()
	sf_cursor = sf_conn.cursor()
	pg_conn = get_postgres_connection()
	pg_cursor = pg_conn.cursor()
	# Set session memory settings
	pg_cursor.execute("SET maintenance_work_mem = '2097151kB';")
	pg_cursor.execute("SET work_mem = '512MB';")
	pg_cursor.execute("SET temp_buffers = '2GB';")
	# Create part table if not exists
	create_part_sql = f"""
	CREATE UNLOGGED TABLE IF NOT EXISTS {part_table} (
		symbol_id TEXT,
		symbol VARCHAR(20) NOT NULL,
		date DATE NOT NULL,
		open NUMERIC(15,4),
		high NUMERIC(15,4),
		low NUMERIC(15,4),
		close NUMERIC(15,4),
		adjusted_close NUMERIC(15,4),
		volume BIGINT,
		dividend_amount NUMERIC(10,6),
		split_coefficient NUMERIC(10,6),
		load_date TIMESTAMP
	);
	"""
	pg_cursor.execute(create_part_sql)
	pg_conn.commit()
	offset = 0
	while True:
		select_query = f"""
		SELECT * FROM RAW.TIME_SERIES_DAILY_ADJUSTED
		WHERE CAST(RIGHT(symbol_id, 3) AS INTEGER) BETWEEN {start_id} AND {end_id}
		ORDER BY SYMBOL, DATE
		LIMIT {batch_size} OFFSET {offset}
		"""
		sf_cursor.execute(select_query)
		rows = sf_cursor.fetchall()
		if not rows:
			break
		rows_sorted = sorted(rows, key=lambda r: (r[1], r[2]))
		temp_csv = tempfile.NamedTemporaryFile(delete=False, mode='w', newline='', suffix='.csv')
		writer = csv.writer(temp_csv)
		for row in rows_sorted:
			writer.writerow(row)
		temp_csv.close()
		with open(temp_csv.name, 'r') as f:
			pg_cursor.copy_expert(
				f"COPY {part_table} (symbol_id, symbol, date, open, high, low, close, adjusted_close, volume, dividend_amount, split_coefficient, load_date) FROM STDIN WITH CSV", f)
		pg_conn.commit()
		os.unlink(temp_csv.name)
		offset += batch_size
	sf_cursor.close()
	sf_conn.close()
	pg_cursor.close()
	pg_conn.close()
	print(f"✅ Finished loading {part_table}")
#!/usr/bin/env python3
"""
Optimized sync for time_series_daily_adjusted - numerical data with larger batches
"""

import time
import json
import snowflake.connector
import psycopg2
from pathlib import Path
from cryptography.hazmat.primitives import serialization
import base64

def get_snowflake_connection():
	"""Create Snowflake connection using RSA key authentication"""
	try:
		key_file_path = 'snowflake_rsa_key.corrected.der.b64'
        
		with open(key_file_path, 'r', encoding='utf-8-sig') as f:
			key_content = f.read().strip()
        
		key_data = base64.b64decode(key_content)
		private_key = serialization.load_der_private_key(key_data, password=None)
        
		pkb = private_key.private_bytes(
			encoding=serialization.Encoding.DER,
			format=serialization.PrivateFormat.PKCS8,
			encryption_algorithm=serialization.NoEncryption()
		)
        
		conn = snowflake.connector.connect(
			account='GIDLNKY-MBC80835',
			user='ETL_USER',
			database='FIN_TRADE_EXTRACT',
			schema='RAW',
			warehouse='FIN_TRADE_WH',
			private_key=pkb,
			autocommit=True
		)
        
		return conn
        
	except Exception as e:
		print(f"Failed to connect to Snowflake: {e}")
		raise

def get_postgres_connection():
	"""Create PostgreSQL connection"""
	try:
		conn = psycopg2.connect(
			host="localhost",
			database="fin_trade_extract_sync", 
			user="postgres",
			password="Glaeken01."
		)
		return conn
	except Exception as e:
		print(f"Failed to connect to PostgreSQL: {e}")
		raise

class OptimizedTimeSeriesSyncer:
	"""Optimized syncer for numerical time series data"""
    
	def __init__(self):
		self.table_name = "time_series_daily_adjusted_new_sync"
		self.checkpoint_file = f"checkpoint_{self.table_name}.json"
		self.sf_conn = get_snowflake_connection()
		self.pg_conn = get_postgres_connection()
		self.sf_cursor = self.sf_conn.cursor()
		self.pg_cursor = self.pg_conn.cursor()
		# Increase memory settings for bulk load
		self.pg_cursor.execute("SET maintenance_work_mem = '2097151kB';")
		self.pg_cursor.execute("SET work_mem = '512MB';")
		self.pg_cursor.execute("SET temp_buffers = '2GB';")
        
		# Optimized for numerical data - much larger batches
		self.batch_size = 50000  # smaller batch size for COPY
    
	def load_checkpoint(self):
		"""Load sync checkpoint if exists"""
		if Path(self.checkpoint_file).exists():
			with open(self.checkpoint_file, 'r') as f:
				return json.load(f)
		return {
			'last_processed_offset': 0,
			'total_processed': 0,
			'total_source_count': 0,
			'start_time': None,
			'table_created': False
		}
    
	def save_checkpoint(self, checkpoint_data):
		"""Save current sync checkpoint"""
		with open(self.checkpoint_file, 'w') as f:
			json.dump(checkpoint_data, f, indent=2)
    
	def analyze_and_create_table(self):
		"""Quick analysis and table creation for time series"""
		print("📊 Analyzing time_series_daily_adjusted...")
        
		# Get basic info
		self.sf_cursor.execute("DESCRIBE TABLE RAW.TIME_SERIES_DAILY_ADJUSTED;")
		columns_info = self.sf_cursor.fetchall()
		print(f"   📋 Columns: {len(columns_info)}")
        
		# Show column structure
		for col in columns_info:
			print(f"      - {col[0]}: {col[1]}")
		# Get total count
		self.sf_cursor.execute("SELECT COUNT(*) FROM RAW.TIME_SERIES_DAILY_ADJUSTED;")
		total_count = self.sf_cursor.fetchone()[0]
		print(f"   📊 Total records: {total_count:,}")
		# Get date range
		self.sf_cursor.execute("""
			SELECT MIN(DATE) as min_date, MAX(DATE) as max_date, COUNT(DISTINCT SYMBOL) as symbols
			FROM RAW.TIME_SERIES_DAILY_ADJUSTED;
		""")
		date_info = self.sf_cursor.fetchone()
		print(f"   📅 Date range: {date_info[0]} to {date_info[1]}")
		print(f"   📈 Unique symbols: {date_info[2]:,}")
		# Estimate sync time for numerical data (much faster)
		estimated_records_per_sec = 2500  # Conservative estimate for numerical data
		estimated_hours = total_count / (estimated_records_per_sec * 3600)
		print(f"   ⏱️  Estimated sync time: {estimated_hours:.1f} hours")
		if estimated_hours > 10:
			print(f"   ⚠️  WARNING: This will take {estimated_hours:.1f} hours and use significant Snowflake credits!")
			response = input("   Continue with full sync? (y/n): ").lower()
			if response != 'y':
				print("   Sync cancelled.")
				return None
		# Create optimized PostgreSQL table
		print("🔧 Creating optimized PostgreSQL table...")
		# Drop existing table
		drop_sql = "DROP TABLE IF EXISTS raw.time_series_daily_adjusted_new_sync;"
		self.pg_cursor.execute(drop_sql)
		self.pg_conn.commit()
		# Create table optimized for time series queries
		create_sql = """
		CREATE UNLOGGED TABLE raw.time_series_daily_adjusted_new_sync (
			symbol_id TEXT,
			symbol VARCHAR(20) NOT NULL,
			date DATE NOT NULL,
			open NUMERIC(15,4),
			high NUMERIC(15,4),
			low NUMERIC(15,4),
			close NUMERIC(15,4),
			adjusted_close NUMERIC(15,4),
			volume BIGINT,
			dividend_amount NUMERIC(10,6),
			split_coefficient NUMERIC(10,6),
			load_date TIMESTAMP
		);
		"""
		self.pg_cursor.execute(create_sql)
		self.pg_conn.commit()
		print("   ✅ Table created (indexes will be added after bulk load)")
		return total_count

	def create_indexes(self):
		"""Create performance indexes after bulk load"""
		print("📊 Creating performance indexes and constraints...")
		indexes = [
			"CREATE INDEX idx_timeseries_symbol_date_new_sync ON raw.time_series_daily_adjusted_new_sync (symbol, date);",
			"CREATE INDEX idx_timeseries_date_new_sync ON raw.time_series_daily_adjusted_new_sync (date);", 
			"CREATE INDEX idx_timeseries_symbol_new_sync ON raw.time_series_daily_adjusted_new_sync (symbol);"
		]
		constraints = [
			"ALTER TABLE raw.time_series_daily_adjusted_new_sync ADD CONSTRAINT pk_timeseries PRIMARY KEY (symbol, date);"
		]
		for idx_sql in indexes:
			self.pg_cursor.execute(idx_sql)
			self.pg_conn.commit()
		for cons_sql in constraints:
			self.pg_cursor.execute(cons_sql)
			self.pg_conn.commit()
		print("   ✅ Indexes and constraints created")

	def sync_time_series_data(self):
		"""Sync time series with optimized batching for numerical data"""
		print("🚀 Starting optimized time series sync...")
		# Load checkpoint
		checkpoint = self.load_checkpoint()
		if not checkpoint.get('table_created'):
			total_count = self.analyze_and_create_table()
			if total_count is None:  # User cancelled
				return 0, 0
			checkpoint.update({
				'total_source_count': total_count,
				'table_created': True,
				'start_time': time.time()
			})
			self.save_checkpoint(checkpoint)
		else:
			total_count = checkpoint['total_source_count']
			print(f"📋 Resuming from checkpoint - {checkpoint['total_processed']:,}/{total_count:,} completed")
		processed = checkpoint.get('last_processed_offset', 0)
		total_processed = checkpoint.get('total_processed', 0)
		print(f"🔄 Using optimized batch size: {self.batch_size:,}")
		print(f"📍 Starting from offset: {processed:,}")
		start_time = time.time()
		last_checkpoint_time = start_time
		import csv, tempfile, os
		def get_part_table(symbol_id):
			# Use last 3 digits of symbol_id to determine part table (40 tables, 25 per table)
			try:
				last_digits = int(str(symbol_id)[-3:])
			except Exception:
				last_digits = 0
			part_index = last_digits // 25 + 1
			if part_index > 40:
				part_index = 40
			return f"raw.time_series_daily_adjusted_sync_part_{part_index}"

		while processed < total_count:
			batch_start_time = time.time()
			print(f"🔄 Processing batch {processed:,} - {min(processed + self.batch_size, total_count):,}")
			# Close and reopen Snowflake connection after each batch
			if hasattr(self, 'sf_cursor'):
				self.sf_cursor.close()
			if hasattr(self, 'sf_conn'):
				self.sf_conn.close()
			self.sf_conn = get_snowflake_connection()
			self.sf_cursor = self.sf_conn.cursor()
			select_query = f"""
			SELECT * FROM RAW.TIME_SERIES_DAILY_ADJUSTED 
			ORDER BY SYMBOL, DATE
			LIMIT {self.batch_size} OFFSET {processed}
			"""
			self.sf_cursor.execute(select_query)
			rows = self.sf_cursor.fetchall()
			if not rows:
				break
			# Group rows by part table
			part_table_groups = {}
			for row in rows:
				part_table = get_part_table(row[0])
				if part_table not in part_table_groups:
					part_table_groups[part_table] = []
				part_table_groups[part_table].append(row)
			for part_table, part_rows in part_table_groups.items():
				# Create part table if not exists
				create_part_sql = f"""
				CREATE UNLOGGED TABLE IF NOT EXISTS {part_table} (
					symbol_id TEXT,
					symbol VARCHAR(20) NOT NULL,
					date DATE NOT NULL,
					open NUMERIC(15,4),
					high NUMERIC(15,4),
					low NUMERIC(15,4),
					close NUMERIC(15,4),
					adjusted_close NUMERIC(15,4),
					volume BIGINT,
					dividend_amount NUMERIC(10,6),
					split_coefficient NUMERIC(10,6),
					load_date TIMESTAMP
				);
				"""
				self.pg_cursor.execute(create_part_sql)
				self.pg_conn.commit()
				# Pre-sort by symbol, date
				part_rows_sorted = sorted(part_rows, key=lambda r: (r[1], r[2]))
				batch_count = len(part_rows_sorted)
				temp_csv = tempfile.NamedTemporaryFile(delete=False, mode='w', newline='', suffix='.csv')
				writer = csv.writer(temp_csv)
				for row in part_rows_sorted:
					writer.writerow(row)
				temp_csv.close()
				try:
					with open(temp_csv.name, 'r') as f:
						self.pg_cursor.copy_expert(
							f"COPY {part_table} (symbol_id, symbol, date, open, high, low, close, adjusted_close, volume, dividend_amount, split_coefficient, load_date) FROM STDIN WITH CSV", f)
					self.pg_conn.commit()
					processed += batch_count
					total_processed += batch_count
					batch_time = time.time() - batch_start_time
					records_per_sec = batch_count / batch_time if batch_time > 0 else 0
					progress_pct = (processed / total_count) * 100
					elapsed_time = time.time() - start_time
					if progress_pct > 0:
						estimated_total_time = elapsed_time / (progress_pct / 100)
						eta_seconds = estimated_total_time - elapsed_time
						eta_formatted = f"{int(eta_seconds//3600)}h {int((eta_seconds%3600)//60)}m"
					else:
						eta_formatted = "calculating..."
					print(f"      ✅ {batch_count:,} rows to {part_table} | {records_per_sec:.0f} rec/sec | Progress: {progress_pct:.1f}% | ETA: {eta_formatted}")
					os.unlink(temp_csv.name)
					# Close and reopen Postgres connection after each part table load
					self.pg_cursor.close()
					self.pg_conn.close()
					self.pg_conn = get_postgres_connection()
					self.pg_cursor = self.pg_conn.cursor()
					# Reset session memory settings
					self.pg_cursor.execute("SET maintenance_work_mem = '2097151kB';")
					self.pg_cursor.execute("SET work_mem = '512MB';")
					self.pg_cursor.execute("SET temp_buffers = '2GB';")
					current_time = time.time()
					if current_time - last_checkpoint_time > 600:
						checkpoint.update({
							'last_processed_offset': processed,
							'total_processed': total_processed,
							'last_checkpoint_time': current_time
						})
						self.save_checkpoint(checkpoint)
						last_checkpoint_time = current_time
						print(f"      💾 Checkpoint saved at {processed:,} records")
				except Exception as e:
					print(f"      ❌ Batch failed for {part_table}: {e}")
					os.unlink(temp_csv.name)
		# Final verification
		print(f"\n✅ Time series sync completed!")
		final_count_query = "SELECT COUNT(*) FROM raw.time_series_daily_adjusted_new_sync;"
		self.pg_cursor.execute(final_count_query)
		final_count = self.pg_cursor.fetchone()[0]
		success_rate = (final_count / total_count) * 100
		total_time = time.time() - checkpoint.get('start_time', start_time)
		avg_records_per_sec = final_count / total_time if total_time > 0 else 0
		print(f"📊 Final Results:")
		print(f"   Source: {total_count:,} records")
		print(f"   Target: {final_count:,} records") 
		print(f"   Success rate: {success_rate:.1f}%")
		print(f"   Total time: {total_time/3600:.1f} hours")
		print(f"   Average speed: {avg_records_per_sec:.0f} records/sec")
		# Create indexes after bulk load
		self.create_indexes()
		# Clean up checkpoint on success
		if success_rate >= 99.9:
			if Path(self.checkpoint_file).exists():
				Path(self.checkpoint_file).unlink()
				print(f"   🧹 Checkpoint file cleaned up")
		return final_count, success_rate

	def __del__(self):
		"""Cleanup connections"""
		try:
			if hasattr(self, 'sf_conn'):
				self.sf_conn.close()
			if hasattr(self, 'pg_conn'):
				self.pg_conn.close()
		except:
			pass
def main():
	print("📈 OPTIMIZED TIME SERIES SYNC - NUMERICAL DATA")
	print("=" * 60)
	print("🎯 Optimizations for numerical data:")
	print("   - Large batch size (150,000 records)")
	print("   - Optimized data types (NUMERIC vs TEXT)")
	print("   - Performance indexes for time series queries")
	print("   - Checkpoint recovery every 10 minutes")
	try:
		batch_size = 50000
		print("🚀 Starting parallel sync for 40 part tables...")
		with multiprocessing.Pool(processes=8) as pool:  # Adjust process count as needed
			pool.starmap(sync_part_table_worker, [(i, batch_size) for i in range(1, 41)])
		print("✅ All part tables loaded in parallel.")
	except KeyboardInterrupt:
		print(f"\n🛑 Sync interrupted by user - partial results may exist.")
	except Exception as e:
		print(f"\n❌ Parallel sync failed: {e}")

if __name__ == "__main__":
	main()
