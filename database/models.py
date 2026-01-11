from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, JSON, Index
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id                     = Column(Integer, primary_key=True)
    email                  = Column(String, unique=True, nullable=False)
    username               = Column(String, nullable=False)
    password_hash          = Column(String, nullable=False)
    role                   = Column(String, default='user')  # admin, user
    is_active              = Column(Boolean, default=True)
    created_at             = Column(DateTime, default=datetime.utcnow)
    two_factor_enabled     = Column(Boolean, default=False)
    notifications_enabled  = Column(Boolean, default=True)
    theme                  = Column(String, default='light')

    # Relations
    projects               = relationship('Project', back_populates='user')
    workflows              = relationship('WorkflowExecution', back_populates='user')
    email_logs             = relationship('EmailLog', back_populates='user')
    rpa_logs               = relationship('RPALog', back_populates='user')
    rule_engine_logs       = relationship('RuleEngineLog', back_populates='user')
    webhook_events         = relationship('WebhookEvent', back_populates='user')

class Project(Base):
    __tablename__ = 'projects'
    id          = Column(Integer, primary_key=True)
    name        = Column(String, nullable=False)
    description = Column(Text)
    created_at  = Column(DateTime, default=datetime.utcnow)
    updated_at  = Column(DateTime, default=datetime.utcnow)

    user_id     = Column(Integer, ForeignKey('users.id'), nullable=False)
    user        = relationship('User', back_populates='projects')

    workflows   = relationship('Workflow', back_populates='project')

class Workflow(Base):
    __tablename__ = 'workflows'
    id          = Column(Integer, primary_key=True)
    name        = Column(String, nullable=False)
    description = Column(Text)
    created_at  = Column(DateTime, default=datetime.utcnow)
    updated_at  = Column(DateTime, default=datetime.utcnow)

    project_id  = Column(Integer, ForeignKey('projects.id'), nullable=True)
    project     = relationship('Project', back_populates='workflows')

class WorkflowExecution(Base):
    __tablename__ = 'workflow_executions'
    id                = Column(Integer, primary_key=True)
    user_id           = Column(Integer, ForeignKey('users.id'))
    workflow_id       = Column(Integer, ForeignKey('workflows.id'))
    status            = Column(String, default='pending')
    started_at        = Column(DateTime, default=datetime.utcnow)
    finished_at       = Column(DateTime)
    custom_steps      = Column(JSON, nullable=True)
    thread_id         = Column(Integer, ForeignKey('conversation_threads.id'), nullable=True)

    user              = relationship('User', back_populates='workflows')
    workflow          = relationship('Workflow')
    thread            = relationship('ConversationThread', back_populates='workflow_executions')

class ConversationThread(Base):
    __tablename__ = 'conversation_threads'
    id             = Column(Integer, primary_key=True)
    customer_email = Column(String, nullable=False, index=True)
    current_state  = Column(String, nullable=False, default='nouvelle_demande')
    created_at     = Column(DateTime, default=datetime.utcnow)
    updated_at     = Column(DateTime, default=datetime.utcnow)

    messages            = relationship('Message', back_populates='thread')
    state_history       = relationship('ConversationStateHistory', back_populates='thread')
    email_logs          = relationship('EmailLog', back_populates='thread')
    workflow_executions = relationship('WorkflowExecution', back_populates='thread')
    rpa_logs            = relationship('RPALog', back_populates='thread')
    rule_engine_logs    = relationship('RuleEngineLog', back_populates='thread')
    webhook_events      = relationship('WebhookEvent', back_populates='thread')

    __table_args__ = (
        Index('ix_conversation_customer_email', 'customer_email'),
    )

class Message(Base):
    __tablename__ = 'messages'
    id          = Column(Integer, primary_key=True)
    thread_id   = Column(Integer, ForeignKey('conversation_threads.id'), nullable=False)
    sender      = Column(String, nullable=False)
    recipient   = Column(String, nullable=False)
    subject     = Column(String)
    body        = Column(Text)
    received_at = Column(DateTime, default=datetime.utcnow)

    thread      = relationship('ConversationThread', back_populates='messages')

class ConversationStateHistory(Base):
    __tablename__ = 'conversation_state_history'
    id          = Column(Integer, primary_key=True)
    thread_id   = Column(Integer, ForeignKey('conversation_threads.id'), nullable=False)
    state       = Column(String, nullable=False)
    changed_at  = Column(DateTime, default=datetime.utcnow)
    message_id  = Column(Integer, ForeignKey('messages.id'), nullable=True)

    thread      = relationship('ConversationThread', back_populates='state_history')
    message     = relationship('Message')

class EmailLog(Base):
    __tablename__ = 'email_logs'
    id                  = Column(Integer, primary_key=True)
    user_id             = Column(Integer, ForeignKey('users.id'))
    thread_id           = Column(Integer, ForeignKey('conversation_threads.id'), nullable=True)
    sender              = Column(String)
    recipient           = Column(String)
    subject             = Column(String)
    category            = Column(String)
    response_generated  = Column(Boolean, default=False)
    timestamp           = Column(DateTime, default=datetime.utcnow)

    user        = relationship('User', back_populates='email_logs')
    thread      = relationship('ConversationThread', back_populates='email_logs')

class RPALog(Base):
    __tablename__ = 'rpa_logs'
    id                        = Column(Integer, primary_key=True)
    user_id                   = Column(Integer, ForeignKey('users.id'))
    workflow_execution_id     = Column(Integer, ForeignKey('workflow_executions.id'))
    thread_id                 = Column(Integer, ForeignKey('conversation_threads.id'), nullable=True)
    agent_name                = Column(String)
    action                    = Column(String)
    status                    = Column(String)
    description               = Column(Text)
    details                   = Column(Text)
    timestamp                 = Column(DateTime, default=datetime.utcnow)

    user                      = relationship('User', back_populates='rpa_logs')
    workflow_execution        = relationship('WorkflowExecution')
    thread                    = relationship('ConversationThread', back_populates='rpa_logs')

class RuleEngineLog(Base):
    __tablename__ = 'rule_engine_logs'
    id          = Column(Integer, primary_key=True)
    user_id     = Column(Integer, ForeignKey('users.id'))
    thread_id   = Column(Integer, ForeignKey('conversation_threads.id'), nullable=True)
    rule_name   = Column(String)
    triggered   = Column(Boolean)
    result      = Column(JSON)
    timestamp   = Column(DateTime, default=datetime.utcnow)

    user        = relationship('User', back_populates='rule_engine_logs')
    thread      = relationship('ConversationThread', back_populates='rule_engine_logs')

class WebhookEvent(Base):
    __tablename__ = 'webhook_events'
    id          = Column(Integer, primary_key=True)
    user_id     = Column(Integer, ForeignKey('users.id'))
    thread_id   = Column(Integer, ForeignKey('conversation_threads.id'), nullable=True)
    source      = Column(String)
    event_type  = Column(String)
    payload     = Column(JSON)
    received_at = Column(DateTime, default=datetime.utcnow)

    user        = relationship('User', back_populates='webhook_events')
    thread      = relationship('ConversationThread', back_populates='webhook_events')
class MemoryEntry(Base):
    __tablename__ = 'memory_entries'
    id        = Column(Integer, primary_key=True)
    thread_id = Column(Integer, ForeignKey('conversation_threads.id'), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    type      = Column(String, nullable=False)    # 'user_msg' ou 'bot_reply'
    content   = Column(Text, nullable=False)
    # On stocke l'embedding sous forme JSON brut
    embedding = Column(JSON, nullable=False)