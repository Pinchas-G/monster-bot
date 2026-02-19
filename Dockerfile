FROM python:3.11-slim

# התקנת ffmpeg וכלים נחוצים
RUN apt-get update && apt-get install -y ffmpeg && apt-get clean

WORKDIR /app

# העתקת דרישות והתקנה
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# העתקת כל שאר הקבצים
COPY . .

# הרצת הבוט
CMD ["python", "main.py"]
