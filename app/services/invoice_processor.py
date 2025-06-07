import base64
import json
import os
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import List

import pandas as pd
from loguru import logger
from openai import OpenAI
from pdf2image import convert_from_bytes
from PIL import Image

from app.config import settings
from app.core.session import get_db
from app.models.db_models import InvoiceData, InvoiceLineItem, UploadedFile

EXTRACTED_DIR = Path("extracted")
UPLOAD_DIR = Path("uploads")

# async def extract_invoice_data_dummy(file: UploadFile) -> InvoiceData:
#     # Mocked invoice data
#     return InvoiceData(
#         invoice_number="INV-001",
#         date="2025-06-02",
#         due_date="2025-06-16",
#         vendor="Acme Customer",
#         total=1000.0,
#         line_items=[
#             {
#                 "description": "Consulting Services",
#                 "quantity": 1,
#                 "unit_amount": 1000.0,
#                 "account_code": "200",
#                 "tax_type": "NONE"
#             }
#         ]
#     )

def encode_image(img_path_or_obj) -> str:
    if isinstance(img_path_or_obj, str):  # Path to an image
        img = Image.open(img_path_or_obj)
    else:  # PIL Image object
        img = img_path_or_obj

    buffered = BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


def convert_pdf_to_image(file_bytes: bytes) -> Image.Image:
    images = convert_from_bytes(file_bytes)
    if len(images) > 5:
        raise ValueError("Input PDF has many pages.")
    return images


def extract_invoice_data(encoded_images: List[str]):
        client = OpenAI(
            base_url="https://api.studio.nebius.ai/v1/", api_key=settings.nebius_api_key
        )

        content = [{"type": "text", "text": settings.get_prompt("extractor")}] + [
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{img}"},
            }
            for img in encoded_images
        ]

        response = client.chat.completions.create(
            model="Qwen/Qwen2-VL-72B-Instruct",
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": """You are an invoice and receipt extraction assistant.""",
                },
                {"role": "user", "content": content},
            ],
        )
        try:
            raw_content = json.loads(response.json())["choices"][0]["message"][
                "content"
            ]
            cleaned_content = (
                raw_content.strip("```json\n")
                .strip("```")
                .replace("\n", "")
                .replace("  ", "")
            )
            return json.loads(cleaned_content)
        except (KeyError, json.JSONDecodeError) as e:
            raise ValueError("Invalid API response format") from e


def load_coa(csv_path: str = settings.base_coa_path) -> str:
    """Reads the COA CSV file and formats it into a structured text prompt."""
    coa = pd.read_csv(csv_path)
    return "\n".join(
        [
            f"{row['Code']} - {row['Name']}: {row['Description']}"
            for _, row in coa.iterrows()
        ]
    )


def generate_coa_prompt(invoice_data: dict, coa_prompt: str) -> str:
    """Generates a structured prompt for QWEN based on invoice data and COA."""
    total_category = invoice_data.get("raw_total_category", "Unknown")
    line_items = invoice_data.get("items", [])
    line_categories_text = "\n".join(
        [f"- {item['raw_line_category']}" for item in line_items]
    )

    return settings.get_prompt("categorizer").format(
        coa_prompt=coa_prompt,
        total_category=total_category,
        line_categories_text=line_categories_text,
    )


def get_categorization(prompt: str) -> dict:
    """Sends the prompt to QWEN and returns parsed categorization."""
    client = OpenAI(
        base_url="https://api.studio.nebius.com/v1/", api_key=settings.nebius_api_key
    )

    response = client.chat.completions.create(
        model="Qwen/Qwen2.5-72B-Instruct",
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": "You are an expert accountant categorizing expenses based on a provided Chart of Accounts (COA).",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return clean_and_parse_response(
        json.loads(response.json())["choices"][0]["message"]["content"]
    )


def clean_and_parse_response(response_text: str) -> dict:
    """Cleans and parses QWEN response by removing markdown and parsing JSON."""
    try:
        cleaned_text = re.sub(
            r"^```json\n|\n```$", "", response_text.strip()
        )  # Remove wrapping backticks
        return json.loads(cleaned_text)
    except json.JSONDecodeError:
        return {"total_category": "Unknown", "line_categories": []}


def merge_categorization(invoice_data: dict, categorization: dict) -> dict:
    """Merges categorized data into the original invoice structure."""
    invoice_data["total_category"] = categorization.get("total_category", "Unknown")

    line_categories = [
        item["category"] for item in categorization.get("line_categories", [])
    ]

    for i, item in enumerate(invoice_data.get("items", [])):
        if i < len(line_categories):
            item["category"] = line_categories[i]
        else:
            item["category"] = "Unknown"
    return invoice_data


def preprocess_input_file(file_bytes: bytes, file_name: str) -> List[str]:
        """
        Preprocesses an input file (image or PDF) and returns a list of encoded images.

        Args:
            file_bytes (bytes): The raw file data.
            file_name (str): The name of the file (used for extension detection).

        Returns:
            List[str]: A list of encoded images.

        Raises:
            ValueError: If the file format is unsupported.
        """
        file_ext = Path(file_name).suffix.lower()

        if file_ext in {".jpg", ".jpeg", ".png"}:
            try:
                img = Image.open(BytesIO(file_bytes))
                return [encode_image(img)]
            except Exception as e:
                raise ValueError(f"Error processing image file: {e}")

        if file_ext == ".pdf":
            try:
                images = convert_pdf_to_image(file_bytes)
                return [encode_image(img) for img in images]
            except Exception as e:
                raise ValueError(f"Error processing PDF file: {e}")

        raise ValueError("Unsupported file format.")

def categorize_invoice(invoice_data: dict, coa_csv_path: str = settings.base_coa_path) -> dict:
    """Takes extracted invoice data, gets COA categories, and updates the invoice dict."""
    coa_text = load_coa(coa_csv_path)
    prompt = generate_coa_prompt(invoice_data, coa_text)
    categorization = get_categorization(prompt)

    return merge_categorization(invoice_data, categorization)


def process_pending_invoices():
    logger.info("Starting background task")
    # Ensure extracted dir exists
    EXTRACTED_DIR.mkdir(exist_ok=True)

    db = next(get_db())  # get the DB session

    # Query all files still pending processing
    pending_files = db.query(UploadedFile).filter(UploadedFile.status == "Pending").all()

    for file in pending_files:

        if not Path(file.path).exists():
            logger.error(f"File {file.filename} not found.")
            continue

        try:
            file_bytes = Path(file.path).read_bytes()
            # Preprocess + Extract
            encoded_imgs = preprocess_input_file(file_bytes, file.filename)
            extracted_data = extract_invoice_data(encoded_imgs)

            # Categorize
            result = categorize_invoice(extracted_data)

            invoice_db = InvoiceData(
                uploaded_file_id=file.id,
                invoice_number=result.get("invoice_number", file.filename.split('.')[0]),
                date=result.get("date", ""),
                due_date=result.get("due_date", ""),
                total_amount=str(result.get("total_amount", "")),
                vendor_name=result.get("vendor_name", ""),
                customer_name=result.get("customer_name", ""),
                currency=result.get("currency", ""),
                vat_percentage=str(result.get("vat_percentage", "")),
                vat_amount=str(result.get("vat_amount", "")),
                raw_total_category=result.get("raw_total_category", ""),
                total_category=result.get("total_category", ""),
            )

            for item in result.get("items", []):
                line_item = InvoiceLineItem(
                    description=item.get("description", ""),
                    quantity=float(item.get("quantity") or 0),
                    unit_price=float(item.get("unit_price") or 0),
                    line_total=float(item.get("line_total") or 0),
                    line_vat=float(item.get("line_vat") or 0),
                    raw_line_category=item.get("raw_line_category", ""),
                    category=item.get("category", ""),
                    tax_type=item.get("tax_type", "NONE"),
                )
                invoice_db.items.append(line_item)

            db.add(invoice_db)

            # Update file status
            file.status = "Processed"

            db.commit()

        except Exception as e:
            logger.error(f"Failed processing {file.filename}: {e}")
            db.rollback()

    db.close()
    logger.info("Background task finished")

