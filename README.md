# UpscaleMe 🚀

Upscale your low-resolution images with AI.

A web application that uses the TAMS/Tensor.art API with the 4x-Ultrasharp upscaler workflow template to enhance image resolution while preserving quality.

![Demo](https://img.shields.io/badge/Status-Production%20Ready-green)
![Python](https://img.shields.io/badge/Python-3.14-blue)
![React](https://img.shields.io/badge/React-18-blue)

## ✨ Features

- 🎯 **Drag-and-drop** image upload interface
- ⚡ **2x and 4x** upscaling options
- 📊 **Real-time** processing status with progress tracking
- 🔄 **Interactive** before/after comparison slider
- 📥 **One-click** download of upscaled images
- 🎨 **Clean UI** with smooth animations
- 🐳 **Docker** ready for easy deployment

## 📋 Image Requirements

- **Format:** JPG, PNG, or WebP
- **Max file size:** 10 MB
- **Max dimensions:** 2048 x 2048 (input)
- **Min dimensions:** 64 x 64

## 🚀 Quick Start (Local Development)

### Prerequisites

- Docker
- TAMS API credentials (App ID and private key)

### 1. Clone the Repository

```bash
git clone https://github.com/sangorrin/upscaleme.git
cd upscaleme
```

### 2. Create Environment File

Create a `.env` file in the project root:

```bash
TAMS_URL=https://ap-east-1.tensorart.cloud
TAMS_APP_ID=your_app_id_here
PRIVATE_KEY_PEM="-----BEGIN PRIVATE KEY-----
your_private_key_here
-----END PRIVATE KEY-----"
```

### 3. Run with Single Command

```bash
./dev.sh
```

This will:
- ✅ Build the development Docker image
- ✅ Start both frontend and backend in containers
- ✅ Mount your code with hot-reload enabled
- ✅ Frontend: http://localhost:3000
- ✅ Backend: http://localhost:8000

**Press Ctrl+C to stop**

## 🐳 Docker Deployment

### Local Development
```bash
./dev.sh
```
Builds and runs the Docker container with volume mounts and hot-reload for backend.

### Production Build

Build the Docker image:
```bash
docker build -t upscaleme .
```

Run the container:
```bash
docker run -p 8000:8000 \
  -e TAMS_URL="https://ap-east-1.tensorart.cloud" \
  -e TAMS_APP_ID="your_app_id" \
  -e PRIVATE_KEY_PEM="-----BEGIN PRIVATE KEY-----
your_private_key_here
-----END PRIVATE KEY-----" \
  upscaleme
```

Access at http://localhost:8000

## ☁️ Deploy to Fly.io

### Initial Setup

1. Install fly.io CLI:
```bash
curl -L https://fly.io/install.sh | sh
```

2. Authenticate:
```bash
fly auth login
```

3. Launch the app:
```bash
fly launch --no-deploy
```

4. Set secrets:
```bash
fly secrets set TAMS_URL="https://ap-east-1.tensorart.cloud"
fly secrets set TAMS_APP_ID="YOUR_APP_ID"
fly secrets set PRIVATE_KEY_PEM="$(cat path/to/private_key.pem)"
```

5. Deploy:
```bash
fly deploy
```

### Useful Fly.io Commands

View logs in real-time:
```bash
fly logs
```

Check app status and running machines:
```bash
fly status
```

List all secrets:
```bash
fly secrets list
```

Update a secret:
```bash
fly secrets set TAMS_APP_ID="new_value"
```

SSH into a running machine:
```bash
fly ssh console
```

### Deployment Troubleshooting

**Deployment fails:**
- Check logs: `fly logs`
- Verify secrets: `fly secrets list`
- Test Docker build locally: `docker build -t test .`

**App not responding:**
- Check machine status: `fly status`
- View error logs: `fly logs`
- Restart machine: `fly machines restart <machine-id>`

**Memory or CPU issues:**
- Increase machine size in `fly.toml`
- Check `fly status` for resource usage

## 🛠️ Technology Stack

### Backend
- **FastAPI** - Modern Python web framework
- **httpx** - Async HTTP client
- **Pillow** - Image validation
- **cryptography** - RSA signature generation for TAMS API

### Frontend
- **React 18** - UI library
- **TypeScript** - Type safety
- **Vite 7** - Fast build tool
- **CSS3** - Animations and styling

### AI Model
- **4x-Ultrasharp Upscaler** - Workflow Template (ID: 949976992252475227)
- **Upscaling Options:** 2x and 4x magnification

## 📁 Project Structure

```
upscaleme/
├── backend/
│   ├── main.py              # FastAPI app with 3 endpoints
│   ├── signature.py         # TAMS API authentication
│   └── requirements.txt     # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/      # React components
│   │   ├── App.tsx          # Main app component
│   │   └── main.tsx         # Entry point
│   ├── package.json         # Node dependencies
│   └── vite.config.ts       # Vite configuration
├── Dockerfile               # Docker build for both local dev and production
├── dev.sh                   # Start local development
└── .env                     # Environment variables (not in repo)
```

## 🔌 API Endpoints

### `POST /api/upload`
Upload an image and create an upscaling job.

**Request:** `multipart/form-data` with:
- `file`: Image file
- `upscale_ratio`: "1" for 2x, "2" for 4x

**Response:**
```json
{
  "status": "success",
  "job_id": "uuid"
}
```

### `GET /api/status/{job_id}`
Get the status of an upscaling job.

**Response:**
```json
{
  "status": "success",
  "job_status": "SUCCESS",
  "progress": 100,
  "message": "Completed!"
}
```

### `GET /api/download/{job_id}`
Download the upscaled image.

**Response:** Image binary (PNG)

## 🔒 Security

- ✅ Environment variables for sensitive data
- ✅ RSA-SHA256 signature authentication for TAMS API
- ✅ Input validation (file type, size, dimensions)
- ✅ No vulnerabilities in dependencies

## 📝 License

MIT License - See [LICENSE](LICENSE) file

## 🙏 Acknowledgments

- Powered by [TAMS/Tensor.art API](https://tensorart.cloud)
- 4x-Ultrasharp upscaler workflow template

## 🐛 Troubleshooting

### Docker won't start
- Ensure Docker is installed and running
- Check `.env` file exists with correct credentials

### Can't access the app
- Frontend: http://localhost:3000
- Backend: http://localhost:8000

### Production Docker build fails
- Ensure `.env` is NOT in the image (it's in `.dockerignore`)
- Pass environment variables at runtime with `-e` flags
- Check Docker has enough memory allocated

---

**Built with ❤️ for artists and creators**