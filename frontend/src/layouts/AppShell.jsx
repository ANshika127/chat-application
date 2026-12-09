import { useState, useEffect, useCallback} from "react";
import { apiRequest } from "../services/api";

import ChatSidebar from "../components/ChatSidebar";
import ChatWorkspace from "../components/ChatWorkspace";
import NavigationRail from "../components/NavigationRail";
import Profile from "../pages/Profile";
import SettingsPage from "../pages/Settings"
import Login from "../pages/Login";
import Register from "../pages/Register";

import "./AppShell.css";

function AppShell() {
  const [selectedChat, setSelectedChat] = useState(null);
  const [chatData, setChatData]= useState([]);
  const [activeView, setActiveView] =useState("home");
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authView, setAuthView] = useState("login");
  const [authToken, setAuthToken] = useState(null);
  const [currentUserId, setCurrentUserId] = useState(null);

  const fetchChats = useCallback(async () => {
  const data = await apiRequest("/chats", {
    token: authToken,
  });

  const formattedChats = await Promise.all(
    data.chats.map(async (chat) => {
      const name = chat.other_user.name || chat.other_user.username;

      let latestMessage = "";
      let latestTime = "";

      try {
        const messageData = await apiRequest(
          `/chats/${chat.chat_id}/messages?limit=1`,
          { token: authToken }
        );

        const messages = messageData.messages || [];
        const latest = messages[messages.length - 1];

        if (latest) {
          latestMessage = latest.content;
          latestTime = latest.sent_at
            ? new Date(latest.sent_at).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })
            : "";
        }
      } catch (error) {
        console.error(
          `Could not load preview for chat ${chat.chat_id}:`,
          error
        );
      }

      return {
        id: chat.chat_id,
        contactId: chat.other_user.user_id,
        name,
        message: latestMessage || "No messages yet.",
        time: latestTime,
        unread: 0,
        avatar: name.charAt(0).toUpperCase(),
        avatarColor: "avatar-olive",
        messages: [],
      };
    })
  );

  return formattedChats;
}, [authToken]);

useEffect(() => {
  if (!authToken) return;

  fetchChats()
    .then((formattedChats) => {
      setChatData(formattedChats);
    })
    .catch((error) => {
      console.error("Couldn't load chats:", error);
    });
}, [authToken, fetchChats]);


  const handleNewChat =  async (contact) =>{
    try{
      const result = await apiRequest("/chats",{
        method: "POST",
        token: authToken,
        body: {
          user_id: contact.id,
        },
      });

      const formattedChats = await fetchChats()
      setChatData(formattedChats);
      
      setSelectedChat(result.chat_id);
      setActiveView("chats");
    } catch (error){
      console.error("Couldnt create chat:",error);
    }
  };

    const handleSelectedChat = (chatId) =>{
    setSelectedChat(chatId);
    setActiveView("chats");

    setChatData((previousChats)=>
      previousChats.map((chat)=>
        chat.id === chatId ? {...chat, unread: 0 } : chat
      )
    );
  }

  const handleLogin = (loginData)=>{
    setAuthToken(loginData.access_token);
    setCurrentUserId(loginData.user_id);
    setIsAuthenticated(true);
    setSelectedChat(null);
    setActiveView("home");
  };

  const handleRegister = () =>{
    setAuthView("login")
  };

  const handleLogout= () =>{
    setAuthToken(null);
    setCurrentUserId(null);
    setIsAuthenticated(false);
    setAuthView("login");
    setActiveView("chats");
    setSelectedChat(null);
    setChatData([]);
  };

  return (
    <>
      {!isAuthenticated ? (
        authView === "register" ? (
          <Register
            onRegister={handleRegister}
            onOpenLogin={() => setAuthView("login")}
          />
        ): (
          <Login
            onLogin={handleLogin}
            onOpenRegister={() => setAuthView("register")}
          />
        )
      ) : (
        <div 
          className={`app-shell ${
            activeView === "profile" 
              ? "profile-active"
              : activeView === "settings"
                ? "settings-active" 
                : ""
            }`}
          >
            <NavigationRail
              activeView={activeView}
              setActiveView={setActiveView}
              onLogout={handleLogout}
              onHomeClick={()=> {
                setSelectedChat(null);
                setActiveView("home");
              }}
            />

            {activeView === "profile" ? (
              <Profile 
                onLogout ={handleLogout}
                authToken = {authToken}
               />
            ) : activeView === "settings" ? (
              <SettingsPage 
                onOpenProfile={()=> setActiveView("profile")}
                onLogout={handleLogout}
              />  
            ) : (
              <>
                <ChatSidebar
                  chats={chatData}
                  selectedChat={selectedChat}
                  setSelectedChat={handleSelectedChat}
                  onNewChat={handleNewChat}
                  authToken={authToken}
                />

                <ChatWorkspace
                  key={selectedChat}
                  chats={chatData}
                  selectedChat={selectedChat}
                  setChatData={setChatData}
                  authToken={authToken}
                  currentUserId={currentUserId}
                />
              </>
            )}
          </div>
      )}    
    </>   
  );
}

export default AppShell;