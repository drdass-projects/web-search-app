"""
CSV processing functionality with background task support.
Handles CSV file processing, analysis, and result generation.
"""
import os
import json
import uuid
import logging
import pandas as pd
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, create_model
import streamlit as st
from agents import search_agent
from background_tasks import task_manager, TaskType

logger = logging.getLogger(__name__)

class CSVProcessor:
    """Handles CSV file processing with background task support"""
    
    def __init__(self):
        self.current_dynamic_model = None
        self.current_output_fields = []
    
    def create_dynamic_model(self, output_fields: List[str]) -> BaseModel:
        """Create a dynamic Pydantic model for CSV output fields"""
        if not output_fields:
            class DefaultOutputModel(BaseModel):
                result: str
            return DefaultOutputModel
        
        field_dict = {field: (str, ...) for field in output_fields}
        DynamicOutputModel = create_model("DynamicOutputModel", **field_dict)
        return DynamicOutputModel
    
    def validate_csv_config(
        self,
        df: pd.DataFrame,
        query_column: str,
        analysis_prompt: str,
        output_fields_input: str
    ) -> Dict[str, Any]:
        """Validate CSV processing configuration"""
        errors = []
        warnings = []
        
        # Check if query column exists
        if query_column not in df.columns:
            errors.append(f"Column '{query_column}' not found in the CSV file.")
        
        # Check if analysis prompt is provided
        if not analysis_prompt.strip():
            errors.append("CSV analysis prompt is required.")
        
        # Check if output fields are provided
        if not output_fields_input.strip():
            errors.append("Output field names are required.")
        
        # Parse output fields
        output_fields = []
        if output_fields_input:
            output_fields = [field.strip() for field in output_fields_input.split(",") if field.strip()]
            if not output_fields:
                errors.append("No valid output fields specified.")
        
        # Check for placeholder in prompt
        if "{input}" not in analysis_prompt:
            warnings.append("The prompt should contain '{input}' placeholder for better results.")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "output_fields": output_fields
        }
    
    def write_checkpoint(self, result: Dict[str, Any], checkpoint_file: str) -> bool:
        """Write processing result to JSON checkpoint file"""
        try:
            # Load existing results
            results = []
            if os.path.exists(checkpoint_file):
                with open(checkpoint_file, 'r') as f:
                    results = json.loads(f.read())
            
            # Add new result
            results.append(result)
            
            # Write back to file
            with open(checkpoint_file, 'w') as f:
                json.dump(results, f, indent=2)
            
            logger.debug(f"Checkpoint updated for id: {result.get('id')}")
            return True
        except Exception as e:
            logger.error(f"Error writing checkpoint for {result.get('id')}: {e}")
            return False
    
    def process_single_row(
        self,
        row: Dict[str, Any],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process a single CSV row"""
        query_column = config["query_column"]
        analysis_prompt = config["analysis_prompt"]
        output_fields = config["output_fields"]
        search_required = config["search_required"]
        
        input_value = row.get(query_column)
        row_id = row.get("deal_id") or row.get("id") or str(uuid.uuid4())
        result = {"id": row_id, "input_value": input_value}
        
        if pd.notna(input_value) and str(input_value).strip() != "":
            try:
                if search_required:
                    logger.debug("CSV processing with search enabled.")
                    # Create a basic web agent for search
                    web_agent = search_agent.create_web_agent(["DuckDuckGo"])
                    search_result = search_agent.run_web_agent(web_agent, str(input_value))
                    
                    if "{search}" in analysis_prompt:
                        prompt_to_use = analysis_prompt.replace("{input}", str(input_value)).replace("{search}", search_result)
                    else:
                        prompt_to_use = analysis_prompt.replace("{input}", str(input_value))
                        prompt_to_use += f"\n\nSearch Results:\n{search_result}"
                else:
                    logger.debug("CSV processing without search.")
                    prompt_to_use = analysis_prompt.replace("{input}", str(input_value))
                
                system_instruction = (
                    f"You are a helpful assistant. Provide the answer in JSON format with the following keys: "
                    f"{', '.join(output_fields)}."
                )
                
                dynamic_model = self.create_dynamic_model(output_fields)
                gpt_response = search_agent.ask_gpt(prompt_to_use, dynamic_model, system_instruction)
                
                if gpt_response:
                    for field in output_fields:
                        try:
                            result[field] = getattr(gpt_response, field, "No data")
                        except Exception as e:
                            result[field] = f"Parsing error: {e}"
                            logger.error(f"Error parsing field {field}: {e}")
                else:
                    for field in output_fields:
                        result[field] = "GPT error"
            
            except Exception as e:
                logger.error(f"Error processing row {row_id}: {e}")
                for field in output_fields:
                    result[field] = f"Processing error: {e}"
        else:
            result["error"] = "No valid input value provided."
            logger.warning(f"CSV row {row_id} missing a valid input value.")
        
        return result
    
    def process_csv_file(
        self,
        df: pd.DataFrame,
        config: Dict[str, Any],
        checkpoint_file: str,
        progress_callback: Optional[callable] = None
    ) -> List[Dict[str, Any]]:
        """Process entire CSV file with progress tracking"""
        query_column = config["query_column"]
        
        # Add ID column if not present
        if "id" not in df.columns:
            df["id"] = [str(uuid.uuid4()) for _ in range(len(df))]
        
        # Check for existing checkpoint
        processed_ids = set()
        if os.path.exists(checkpoint_file):
            try:
                with open(checkpoint_file, 'r') as f:
                    checkpoint_data = json.load(f)
                    processed_ids = set(str(item.get('id', '')) for item in checkpoint_data)
                logger.info(f"Found {len(processed_ids)} already processed rows in checkpoint.")
            except Exception as e:
                logger.error(f"Error loading checkpoint: {e}")
        
        # Filter out already processed rows
        df_to_process = df[~df["id"].astype(str).isin(processed_ids)]
        total_rows = len(df_to_process)
        
        if total_rows == 0:
            logger.info("No new rows to process.")
            return []
        
        results = []
        processed_count = 0
        
        for _, row in df_to_process.iterrows():
            try:
                result = self.process_single_row(row.to_dict(), config)
                self.write_checkpoint(result, checkpoint_file)
                results.append(result)
                
                processed_count += 1
                progress = (processed_count / total_rows) * 100
                
                if progress_callback:
                    progress_callback(progress, f"Processed {processed_count}/{total_rows} rows")
                
                logger.debug(f"Processed CSV row {result.get('id')} ({processed_count}/{total_rows})")
                
            except Exception as e:
                logger.error(f"Error processing row: {e}")
                error_result = {
                    "id": row.get("id", str(uuid.uuid4())),
                    "input_value": row.get(query_column, ""),
                    "error": f"Processing failed: {e}"
                }
                results.append(error_result)
                processed_count += 1
                
                if progress_callback:
                    progress = (processed_count / total_rows) * 100
                    progress_callback(progress, f"Processed {processed_count}/{total_rows} rows (with errors)")
        
        return results
    
    def create_csv_processing_task(
        self,
        user_id: str,
        file_name: str,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> str:
        """Create a background task for CSV processing"""
        # Save DataFrame and config to temporary JSON files for the background task
        temp_csv_path = f"/tmp/csv_processing_{uuid.uuid4()}.json"
        temp_config_path = f"/tmp/csv_config_{uuid.uuid4()}.json"
        
        try:
            # Convert DataFrame to JSON format
            df_json = df.to_dict('records')
            with open(temp_csv_path, 'w') as f:
                json.dump(df_json, f)
            
            with open(temp_config_path, 'w') as f:
                json.dump(config, f)
            
            metadata = {
                "file_name": file_name,
                "data_path": temp_csv_path,
                "config_path": temp_config_path,
                "total_rows": len(df)
            }
            
            task_id = task_manager.create_task(
                task_type=TaskType.CSV_PROCESSING,
                title=f"Processing CSV: {file_name}",
                description=f"Processing {len(df)} rows with AI analysis",
                user_id=user_id,
                metadata=metadata
            )
            
            return task_id
            
        except Exception as e:
            logger.error(f"Failed to create CSV processing task: {e}")
            raise

def csv_processing_handler(task_id: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Background task handler for CSV processing"""
    import json
    
    data_path = metadata["data_path"]
    config_path = metadata["config_path"]
    file_name = metadata["file_name"]
    
    try:
        # Load data and config from JSON files
        with open(data_path, 'r') as f:
            df_data = json.load(f)
        df = pd.DataFrame(df_data)
        
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Setup checkpoint file (JSON format)
        checkpoint_file = f"{os.path.splitext(file_name)[0]}_partial_results.json"
        
        # Process CSV with progress callback
        def progress_callback(progress: float, message: str):
            task_manager.update_task_progress(task_id, progress, message)
        
        processor = CSVProcessor()
        results = processor.process_csv_file(df, config, checkpoint_file, progress_callback)
        
        # Combine with any existing checkpoint data
        final_results = []
        if os.path.exists(checkpoint_file):
            with open(checkpoint_file, 'r') as f:
                final_results = json.load(f)
        
        # Clean up temporary files
        os.remove(data_path)
        os.remove(config_path)
        
        return {
            "total_processed": len(final_results),
            "checkpoint_file": checkpoint_file,
            "success": True
        }
        
    except Exception as e:
        logger.error(f"CSV processing task failed: {e}")
        # Clean up temporary files on error
        try:
            os.remove(data_path)
            os.remove(config_path)
        except:
            pass
        raise

# Register the CSV processing handler
task_manager.register_handler(TaskType.CSV_PROCESSING, csv_processing_handler)

# Global CSV processor instance
csv_processor = CSVProcessor()