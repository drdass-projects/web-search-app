# Enhanced Web Search & Analysis Application

A powerful Streamlit application that combines AI-powered web search with CSV analysis capabilities, featuring background task processing and an intuitive user interface.

## 🌟 Features

### Core Functionality
- **AI-Powered Chat**: Interactive chat with web search integration using DuckDuckGo and Google Search
- **CSV Analysis**: Bulk processing of CSV files with AI analysis and web search
- **Background Tasks**: Non-blocking task processing for large operations
- **User Authentication**: Secure login system with session management
- **Task Management**: Real-time monitoring and management of background tasks

### Enhanced Features
- **Modular Architecture**: Clean separation of concerns across multiple modules
- **MongoDB Integration**: Reliable data storage for users and tasks
- **JSON-based Checkpoints**: Persistent storage for partial results
- **Comprehensive Error Handling**: User-friendly error messages and admin debugging
- **Responsive UI**: Modern interface with progress tracking and status indicators
- **Query Refinement**: AI-powered optimization of search queries

## 📁 Project Structure

```
web-search-app/
├── Home.py                 # Main entry point (backward compatibility)
├── main.py                 # New modular main application
├── config.py               # Configuration management
├── auth.py                 # Authentication and session management
├── database.py             # MongoDB connection and operations
├── agents.py               # AI agents and search functionality
├── csv_processor.py        # CSV processing with background tasks
├── background_tasks.py     # Task queue and management (MongoDB-based)
├── ui_components.py        # UI components and task management interface
├── error_handling.py       # Comprehensive error handling
├── requirements.txt        # Python dependencies
└── README.md              # This file
```

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- MongoDB instance
- OpenAI API key

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd web-search-app
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
Create a `.env` file with:
```env
MONGO_URI=mongodb://your-mongodb-connection-string
MONGO_USERS_DATABASE=your-users-database
MONGO_USERS_COLLECTION=your-users-collection
MONGO_TASKS_DATABASE=web_search_tasks
MONGO_TASKS_COLLECTION=background_tasks
OPENAI_API_KEY=your-openai-api-key

# Optional settings
MAX_LOGIN_ATTEMPTS=5
SESSION_TIMEOUT_MINUTES=60
MAX_CONCURRENT_TASKS=3
TASK_CLEANUP_HOURS=24
```

4. Run the application:
```bash
streamlit run Home.py
```

## 📊 Usage

### Chat Interface
1. Select your preferred search engines in the sidebar
2. Enable query refinement for better results
3. Start chatting - the AI will search the web and provide comprehensive answers

### CSV Analysis
1. Upload a CSV file
2. Configure analysis settings:
   - Select the input column
   - Define output fields
   - Write an analysis prompt
   - Enable/disable web search
3. Start analysis - it runs in the background
4. Monitor progress in the Task Management page

### Task Management
- View all your tasks with real-time status updates
- Monitor progress with visual indicators
- Cancel running tasks if needed
- Filter tasks by status
- Admin users can cleanup old tasks

## 🏗️ Architecture

### Modular Design
The application is built with a clean, modular architecture:

- **Authentication Layer**: Secure user management with session handling
- **Data Layer**: MongoDB for persistent storage, JSON for temporary files
- **Business Logic**: Separated into specialized modules for different concerns
- **UI Layer**: Reusable components with consistent styling
- **Error Handling**: Centralized error management with user-friendly messages

### Background Task System
- **MongoDB-based**: Uses existing MongoDB instance for task storage
- **Thread-based Processing**: Concurrent task execution with configurable limits
- **Progress Tracking**: Real-time progress updates and status monitoring
- **Error Recovery**: Comprehensive error handling and retry mechanisms

### Key Improvements
1. **Consistency**: Unified error handling and user experience
2. **Reliability**: Robust task processing with checkpoints and recovery
3. **Maintainability**: Modular code structure for easy updates
4. **User Experience**: Intuitive interface with real-time feedback
5. **Scalability**: Background processing for large operations

## 🔧 Configuration

### Environment Variables
| Variable | Description | Default |
|----------|-------------|---------|
| `MONGO_URI` | MongoDB connection string | Required |
| `MONGO_USERS_DATABASE` | Users database name | Required |
| `MONGO_USERS_COLLECTION` | Users collection name | Required |
| `MONGO_TASKS_DATABASE` | Tasks database name | `web_search_tasks` |
| `MONGO_TASKS_COLLECTION` | Tasks collection name | `background_tasks` |
| `OPENAI_API_KEY` | OpenAI API key | Required |
| `MAX_LOGIN_ATTEMPTS` | Maximum failed login attempts | `5` |
| `SESSION_TIMEOUT_MINUTES` | Session timeout in minutes | `60` |
| `MAX_CONCURRENT_TASKS` | Max concurrent background tasks | `3` |
| `TASK_CLEANUP_HOURS` | Hours before cleaning old tasks | `24` |

## 📝 API Reference

### Task Types
- `CSV_PROCESSING`: Bulk CSV analysis with AI
- `WEB_SEARCH`: Individual web search operations
- `BULK_SEARCH`: Multiple search operations

### Task Status
- `PENDING`: Waiting to be processed
- `RUNNING`: Currently being processed
- `COMPLETED`: Successfully finished
- `FAILED`: Encountered an error
- `CANCELLED`: Cancelled by user

## 🐛 Troubleshooting

### Common Issues
1. **MongoDB Connection Error**: Check your `MONGO_URI` and network connectivity
2. **OpenAI API Error**: Verify your `OPENAI_API_KEY` and quota
3. **Task Not Starting**: Check if you've reached `MAX_CONCURRENT_TASKS`
4. **Session Expired**: Sessions timeout after `SESSION_TIMEOUT_MINUTES`

### Debug Mode
Admin users can see detailed error information and stack traces for debugging.

## 🔒 Security

- Password hashing with SHA-256
- Session-based authentication
- User access expiration checking
- Rate limiting for failed login attempts
- Admin-only debugging information

## 📈 Performance

- Background task processing for large operations
- MongoDB indexing for fast queries
- JSON checkpoints for partial results
- Configurable concurrent task limits
- Automatic cleanup of old tasks

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.