# Use an official Python runtime as a parent image
FROM python:3.10-slim-bullseye

# Set the working directory in the container
WORKDIR /app

# Install system dependencies for LaTeX compilation and other tools
# texlive-full is very large, for production consider texlive-xetex and specific fonts
RUN apt-get update && 
    apt-get install -y --no-install-recommends 
        texlive-xetex 
        texlive-fonts-recommended 
        texlive-latex-extra 
        latexmk 
        fonts-wqy-zenhei 
        build-essential 
        # Clean up to reduce image size
        && rm -rf /var/lib/apt/lists/*

# Copy the requirements file into the working directory
COPY prompt_synthesis_engine/requirements.txt .

# Install any needed Python packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project code into the container
COPY . .

# Set environment variables (replace with your actual API key or use Docker secrets)
ENV OPENAI_API_KEY="your_openai_api_key_here" # Placeholder: IMPORTANT to use actual key or secrets in production

# Make port 8000 available to the world outside this container
EXPOSE 8000

# Run the uvicorn server when the container starts
# The --host 0.0.0.0 is essential for the app to be accessible from outside the container
# Use --workers if you need multiple worker processes
CMD ["uvicorn", "prompt_synthesis_engine.main:app", "--host", "0.0.0.0", "--port", "8000"]
