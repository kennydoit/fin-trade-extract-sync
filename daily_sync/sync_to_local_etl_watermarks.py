#!/usr/bin/env python3
"""
Daily sync for ETL_WATERMARKS table from Snowflake to local PostgreSQL.
This table tracks which tables need updating.
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

import time
import json
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class ETLWatermarksSyncer:
	"""Syncer for ETL_WATERMARKS table."""
    
	def __init__(self):
		self.config = Config()
		self.sf_connection = SnowflakeConnection(self.config)
		self.pg_connection = PostgreSQLConnection(self.config)
		self.table_name = 'etl_watermarks'
    
	def create_nullable_ddl_for_table(self):
		"""Create PostgreSQL DDL with proper nullable columns."""
        
		print(f"   📋 Generating DDL for {self.table_name}...")
        
		try:
			snowflake_table = f"RAW.{self.table_name.upper()}"
			postgres_table = f"raw.{self.table_name}"
            
			with self.sf_connection.get_connection() as conn:
				cursor = conn.cursor()
				cursor.execute(f"DESCRIBE TABLE {snowflake_table}")
				columns = cursor.fetchall()
                
				# Generate PostgreSQL DDL with nullable columns
				ddl_lines = [
					f"-- PostgreSQL DDL for {snowflake_table} sync",
					f"-- All columns nullable to handle real-world data",
					"",
					"CREATE SCHEMA IF NOT EXISTS raw;",
					"",
					f"DROP TABLE IF EXISTS {postgres_table} CASCADE;",
					"",
					f"CREATE TABLE {postgres_table} ("
				]
                
				for i, (col_name, col_type, nullable, default, *extra) in enumerate(columns):
					pg_col_name = col_name.lower()
                    
					# Map Snowflake types to PostgreSQL types
					if 'VARCHAR' in col_type:
						if '16777216' in col_type:  # Large text
							pg_type = 'TEXT'
						else:
							pg_type = col_type.replace('VARCHAR', 'VARCHAR')
					elif 'NUMBER' in col_type:
						pg_type = col_type.replace('NUMBER', 'NUMERIC')
					elif col_type == 'DATE':
						pg_type = 'DATE'
					elif col_type == 'TIMESTAMP_NTZ':
						pg_type = 'TIMESTAMP'
					elif col_type == 'FLOAT':
						pg_type = 'DOUBLE PRECISION'
					elif col_type == 'ARRAY':
						pg_type = 'JSONB'  # Store arrays as JSONB
					else:
						pg_type = 'TEXT'  # Default fallback
                    
					# Make all columns nullable for flexibility
					# Only enforce NOT NULL for absolute critical fields
					null_constraint = ""
					if col_name in ['SYMBOL_ID', 'TABLE_NAME']:
						null_constraint = " NOT NULL"
                    
					comma = "," if i < len(columns) - 1 else ""
					ddl_lines.append(f"    {pg_col_name} {pg_type}{null_constraint}{comma}")
                
				ddl_lines.extend([
					");",
					"",
					"-- Add indexes for performance"
				])
                
				# Add common indexes
				if any(col[0] == 'SYMBOL' for col in columns):
					ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_symbol ON {postgres_table}(symbol);")
                
				if any(col[0] == 'DATE' for col in columns):
					ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_date ON {postgres_table}(date);")
                
				if any(col[0] == 'LOAD_DATE' for col in columns):
					ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_load_date ON {postgres_table}(load_date);")
                
				if any(col[0] == 'SYMBOL_ID' for col in columns):
					ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_symbol_id ON {postgres_table}(symbol_id);")
                
				if any(col[0] == 'TABLE_NAME' for col in columns):
					ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_table_name ON {postgres_table}(table_name);")
                
				# Write DDL file
				ddl_content = "\n".join(ddl_lines)
				ddl_file = Path(f"{self.table_name}_postgres_ddl.sql")
                
				with open(ddl_file, 'w') as f:
					f.write(ddl_content)
                
				print(f"   ✅ DDL created: {ddl_file}")
				return ddl_file
                
		except Exception as e:
			print(f"   ❌ Error creating DDL for {self.table_name}: {e}")
			return None
    
	def setup_table(self):
		"""Setup PostgreSQL table using DDL."""
        
		print(f"🗄️  SETTING UP {self.table_name.upper()} TABLE")
		print("-" * 50)
        
		# Create DDL file
		ddl_file = self.create_nullable_ddl_for_table()
		if not ddl_file:
			return False
        
		try:
			with open(ddl_file, 'r') as f:
				ddl_sql = f.read()
            
			with self.pg_connection.get_connection() as conn:
				cursor = conn.cursor()
                
				print(f"   📋 Executing DDL...")
				cursor.execute(ddl_sql)
				conn.commit()
                
				# Verify table creation
				schema, table = f"raw.{self.table_name}".split('.')
				cursor.execute("""
					SELECT COUNT(*) FROM information_schema.tables 
					WHERE table_schema = %s AND table_name = %s
				""", (schema, table))
                
				table_exists = cursor.fetchone()[0] > 0
                
				if table_exists:
					print(f"   ✅ {self.table_name} table created successfully")
					return True
				else:
					print(f"   ❌ {self.table_name} table creation verification failed")
					return False
                    
		except Exception as e:
			print(f"   ❌ Error setting up {self.table_name} table: {e}")
			return False
    
	def sync_table_data(self, batch_size=2000):
		"""Sync data for the table."""
        
		print(f"\n💫 SYNCING {self.table_name.upper()} DATA")
		print("-" * 50)
        
		snowflake_table = f"RAW.{self.table_name.upper()}"
		postgres_table = f"raw.{self.table_name}"
        
		try:
			with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
				sf_cursor = sf_conn.cursor()
				pg_cursor = pg_conn.cursor()
                
				# Get actual record count
				print(f"   📊 Counting source records...")
				sf_cursor.execute(f"SELECT COUNT(*) FROM {snowflake_table}")
				total_records = sf_cursor.fetchone()[0]
				print(f"   📈 Total records to sync: {total_records:,}")
                
				# Clear target table
				print(f"   🗑️  Clearing target table...")
				pg_cursor.execute(f"TRUNCATE TABLE {postgres_table}")
				pg_conn.commit()
                
				# Get column names and types
				sf_cursor.execute(f"DESCRIBE TABLE {snowflake_table}")
				column_info = sf_cursor.fetchall()
				columns = [col[0] for col in column_info]
				column_types = {col[0]: col[1] for col in column_info}
                
				# Generate SELECT and INSERT statements
				select_columns = ", ".join(columns)
				insert_placeholders = ", ".join(["%s"] * len(columns))
                
				insert_sql = f"""
					INSERT INTO {postgres_table} ({", ".join(col.lower() for col in columns)})
					VALUES ({insert_placeholders})
				"""
                
				select_sql = f"""
					SELECT {select_columns}
					FROM {snowflake_table}
				"""
                
				# Add ORDER BY if available
				if 'DATE' in columns:
					select_sql += " ORDER BY DATE"
				elif 'LOAD_DATE' in columns:
					select_sql += " ORDER BY LOAD_DATE"
				elif 'SYMBOL' in columns:
					select_sql += " ORDER BY SYMBOL"
                
				print(f"   🔄 Streaming data in batches of {batch_size:,}...")
				sf_cursor.execute(select_sql)
                
				batch = []
				processed = 0
				start_time = time.time()
                
				while True:
					rows = sf_cursor.fetchmany(batch_size)
					if not rows:
						break
                    
					# Process rows (handle special data types)
					processed_rows = []
					for row in rows:
						processed_row = []
						for i, value in enumerate(row):
							col_name = columns[i]
							col_type = column_types[col_name]
                            
							# Handle ARRAY types - convert to JSON string
							if col_type == 'ARRAY' and value is not None:
								try:
									# Convert array to JSON string
									processed_row.append(json.dumps(value) if value else None)
								except:
									processed_row.append(str(value) if value else None)
							else:
								processed_row.append(value)
                        
						processed_rows.append(tuple(processed_row))
                    
					batch.extend(processed_rows)
                    
					if len(batch) >= batch_size:
						# Insert batch
						pg_cursor.executemany(insert_sql, batch)
						pg_conn.commit()
                        
						processed += len(batch)
						elapsed = time.time() - start_time
						rate = processed / elapsed if elapsed > 0 else 0
						progress = (processed / total_records) * 100
                        
						print(f"   📦 Processed {processed:,}/{total_records:,} records ({progress:.1f}%) - {rate:.0f} records/sec")
						batch = []
                
				# Insert remaining records
				if batch:
					pg_cursor.executemany(insert_sql, batch)
					pg_conn.commit()
					processed += len(batch)
                
				# Final statistics
				elapsed = time.time() - start_time
				rate = processed / elapsed if elapsed > 0 else 0
                
				print(f"   ✅ {self.table_name} sync completed!")
				print(f"   📊 Total processed: {processed:,} records")
				print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
				print(f"   🚀 Average rate: {rate:.0f} records/sec")
                
				# Verify data in PostgreSQL
				pg_cursor.execute(f"SELECT COUNT(*) FROM {postgres_table}")
				pg_count = pg_cursor.fetchone()[0]
                
				print(f"   🔍 Verification: {pg_count:,} records in PostgreSQL")
                
				if pg_count == total_records:
					print(f"   ✅ Data integrity verified - counts match!")
					return True
				else:
					print(f"   ⚠️  Count mismatch: {total_records:,} source vs {pg_count:,} target")
					return False
                    
		except Exception as e:
			print(f"   ❌ Error during {self.table_name} sync: {e}")
			return False
    
	def sync(self):
		"""Execute the full sync process."""
        
		print("🔧 ETL_WATERMARKS DAILY SYNC")
		print("=" * 50)
        
		start_time = time.time()
        
		# Step 1: Setup table
		if not self.setup_table():
			print(f"❌ Failed to setup {self.table_name} table. Exiting.")
			return False
        
		# Step 2: Sync data
		if not self.sync_table_data():
			print(f"❌ Failed to sync {self.table_name} data. Check logs.")
			return False
        
		elapsed = time.time() - start_time
        
		# Get actual record count for reporting
		with self.pg_connection.get_connection() as conn:
			cursor = conn.cursor()
			cursor.execute(f"SELECT COUNT(*) FROM raw.{self.table_name}")
			actual_records = cursor.fetchone()[0]
        
		print(f"\n✅ {self.table_name.upper()} sync completed successfully!")
		print(f"   📊 Records synced: {actual_records:,}")
		print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
        
		return True

def main():
	"""Main execution function."""
	syncer = ETLWatermarksSyncer()
	success = syncer.sync()
	
	if not success:
		exit(1)

if __name__ == "__main__":
	main()
