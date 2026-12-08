import { io } from 'socket.io-client';
import { API_BASE_URL } from './client';

class SocketService {
  constructor() {
    this.socket = null;
    this.roomId = null;
    this.listeners = new Map();
  }

  connect(token) {
    if (this.socket) {
      if (token) this.socket.auth = { token };
      if (this.socket.connected) return;
      this.socket.connect();
      return;
    }

    if (!token) return;
    this.socket = io(API_BASE_URL, {
      auth: { token },
      transports: ['websocket', 'polling'],
    });

    this.socket.on('connect', () => {
      if (this.roomId !== null) this.socket.emit('joinroom', { room_id: this.roomId });
    });

    this.socket.on('disconnect', () => {
      console.log('Socket disconnected');
    });

    this.socket.on('error', (err) => {
      console.error('Socket error:', err);
    });
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
    this.roomId = null;
  }

  joinRoom(roomId) {
    this.roomId = roomId;
    this.emit('joinroom', { room_id: roomId });
  }

  leaveRoom(roomId) {
    if (this.roomId === roomId) {
      this.roomId = null;
      this.emit('leaveroom', { room_id: roomId });
    }
  }

  emit(event, data) {
    if (this.socket && this.socket.connected) {
      this.socket.emit(event, data);
    }
  }

  on(event, callback) {
    if (!this.socket) return;
    this.socket.on(event, callback);
    
    // Store reference for easier cleanup
    if (!this.listeners.has(event)) {
      this.listeners.set(event, []);
    }
    this.listeners.get(event).push(callback);
  }

  off(event, callback) {
    if (!this.socket) return;
    if (callback) {
      this.socket.off(event, callback);
      const eventListeners = this.listeners.get(event);
      if (eventListeners) {
        this.listeners.set(event, eventListeners.filter(cb => cb !== callback));
      }
    } else {
      this.socket.off(event);
      this.listeners.delete(event);
    }
  }

  // Helper methods for specific events
  sendChatMessage(message, userId, roomId) {
    this.emit('chatmessage', { message, user_id: userId, room_id: roomId });
  }

  sendWhiteboardUpdate(data, roomId) {
    this.emit('whiteboard_update', { ...data, room_id: roomId });
  }

  sendWebcamLoad(loadScore, userId, roomId) {
    this.emit('webcam_load_update', { load_score: loadScore, user_id: userId, room_id: roomId });
  }
}

export const socketService = new SocketService();
