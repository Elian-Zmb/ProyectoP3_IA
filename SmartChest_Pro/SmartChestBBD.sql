USE master;
GO

-- 1. LOGIN PARA EL DESARROLLADOR (Control Total)
CREATE LOGIN Dev_SmartChest WITH PASSWORD = 'ClaveSeguraDev_2026', CHECK_POLICY = OFF;

-- 2. LOGIN PARA LA APLICACIÓN / USUARIOS (Acceso Restringido)
CREATE LOGIN App_SmartChest_User WITH PASSWORD = 'ClaveApp_SmartChest_2026', CHECK_POLICY = OFF;

GO
CREATE DATABASE SmartChestDB;
GO

GO
USE SmartChestDB;
GO

-- CREAR USUARIOS DE BASE DE DATOS ASOCIADOS A LOS LOGINS
CREATE USER DevUser FOR LOGIN Dev_SmartChest;
CREATE USER AppUser FOR LOGIN App_SmartChest_User;

-- ASIGNAR ROLES DE PERMISOS
-- El Desarrollador es dueño de la base de datos
ALTER ROLE db_owner ADD MEMBER DevUser;

-- El Usuario de la App solo puede leer y escribir datos (sin borrar tablas)
ALTER ROLE db_datareader ADD MEMBER AppUser;
ALTER ROLE db_datawriter ADD MEMBER AppUser;
GO

-- =============================================
-- PROYECTO: SmartChest - Base de Datos Médica
-- ARQUITECTURA: Relacional Normalizada (3NF)
-- =============================================

-- 1. TABLA DE ROLES (Evita repetición de nombres de roles)
CREATE TABLE Roles (
    id_rol INT PRIMARY KEY IDENTITY(1,1),
    nombre_rol VARCHAR(50) NOT NULL UNIQUE
);

-- 2. TABLA DE USUARIOS (Acceso y Biometría FaceID)
CREATE TABLE Usuarios (
    id_usuario INT PRIMARY KEY IDENTITY(1,1),
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(MAX) NOT NULL,
    nombre_completo VARCHAR(150) NOT NULL, -- Nombre para mostrar tras FaceID
    email VARCHAR(100) UNIQUE,
    id_rol INT NOT NULL,
    face_embedding VARBINARY(MAX) NULL,    -- Vector para el modelo de FaceID
    fecha_creacion DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Usuario_Rol FOREIGN KEY (id_rol) REFERENCES Roles(id_rol)
);

-- 3. Tabla de Pacientes: Datos exclusivos de salud
CREATE TABLE Pacientes (
    id_paciente VARCHAR(20) PRIMARY KEY,   -- ID clínico (PAC-XXXX)
    id_usuario INT NOT NULL UNIQUE,         -- Relación 1:1 con Usuario
    fecha_nacimiento DATE NULL,
    genero CHAR(1),
    CONSTRAINT FK_Paciente_Usuario FOREIGN KEY (id_usuario) REFERENCES Usuarios(id_usuario)
);

-- 4. TABLA DE SOLICITUDES (Bandeja de entrada del Especialista)
CREATE TABLE Solicitudes (
    id_solicitud INT PRIMARY KEY IDENTITY(1,1),
    id_paciente VARCHAR(20) NOT NULL,
    ruta_imagen_original VARCHAR(MAX) NOT NULL,
    mensaje_paciente TEXT NULL,
    estado VARCHAR(20) DEFAULT 'Pendiente', -- Pendiente, Procesado, Rechazado
    fecha_solicitud DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Solicitud_Paciente FOREIGN KEY (id_paciente) REFERENCES Pacientes(id_paciente)
);

-- 5. TABLA DE ENFERMEDADES (Catálogo para el modelo Multi-Clase)
CREATE TABLE Enfermedades (
    id_enfermedad INT PRIMARY KEY IDENTITY(1,1),
    nombre_enfermedad VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT NULL
);

-- 6. TABLA DE DIAGNÓSTICOS (Resultados de IA y Validación Médica)
CREATE TABLE Diagnosticos (
    id_diagnostico INT PRIMARY KEY IDENTITY(1,1),
    id_paciente VARCHAR(20) NOT NULL,
    id_solicitud INT NULL, -- Opcional, si viene de una solicitud previa
    id_enfermedad INT NOT NULL, -- Relación con el nuevo modelo multi-clase
    porcentaje_confianza FLOAT NOT NULL,
    ruta_imagen_procesada VARCHAR(MAX) NOT NULL,
    observaciones_especialista TEXT NULL,
    fecha_analisis DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Diagnostico_Paciente FOREIGN KEY (id_paciente) REFERENCES Pacientes(id_paciente),
    CONSTRAINT FK_Diagnostico_Solicitud FOREIGN KEY (id_solicitud) REFERENCES Solicitudes(id_solicitud),
    CONSTRAINT FK_Diagnostico_Enfermedad FOREIGN KEY (id_enfermedad) REFERENCES Enfermedades(id_enfermedad)
);

-- =============================================
-- INSERCIÓN DE DATOS MAESTROS (Semillas)
-- =============================================

-- Roles
INSERT INTO Roles (nombre_rol) VALUES ('Especialista'), ('Paciente');

-- Enfermedades (Las 5 mínimas requeridas para el nuevo modelo)
INSERT INTO Enfermedades (nombre_enfermedad) VALUES 
('Normal'), 
('Neumonía'), 
('Derrame Pleural'), 
('Atelectasia'), 
('Edema Pulmonar'),
('Tuberculosis');
GO

-- El usuario de la app no puede borrar diagnósticos ni pacientes (integridad médica)
DENY DELETE ON dbo.Diagnosticos TO AppUser;
DENY DELETE ON dbo.Pacientes TO AppUser;

-- Solo permitimos borrar en Solicitudes si el especialista lo decide
GRANT DELETE ON dbo.Solicitudes TO AppUser;

--Registro del especialista
INSERT INTO Usuarios (username, password_hash, email, id_rol, face_embedding)
VALUES (
    'dr_admin', 
    '12345',
    'especialista@smartchest.com', 
    (SELECT id_rol FROM Roles WHERE nombre_rol = 'Especialista'), 
    NULL -- El FaceID se registrará después desde la interfaz
);