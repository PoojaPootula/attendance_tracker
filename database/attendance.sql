CREATE DATABASE  IF NOT EXISTS `attendance_db` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `attendance_db`;
-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: attendance_db
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `amenities`
--

DROP TABLE IF EXISTS `amenities`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `amenities` (
  `amenity_id` int NOT NULL AUTO_INCREMENT,
  `amenity_name` varchar(100) NOT NULL,
  `max_capacity` int unsigned DEFAULT NULL,
  `maintenance_mode` boolean NOT NULL DEFAULT FALSE,
  `is_active` boolean NOT NULL DEFAULT TRUE,
  `society_id` int DEFAULT NULL,
  PRIMARY KEY (`amenity_id`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `amenities`
--

LOCK TABLES `amenities` WRITE;
/*!40000 ALTER TABLE `amenities` DISABLE KEYS */;
INSERT INTO `amenities` (`amenity_id`, `amenity_name`, `society_id`)
VALUES (1,'Gym',1),(2,'Table Tennis',1),(3,'Carroms',1),(4,'Swimming Pool',1);
/*!40000 ALTER TABLE `amenities` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `attendance`
--

DROP TABLE IF EXISTS `attendance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `attendance` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `flat` varchar(20) NOT NULL,
  `member_id` varchar(50) NOT NULL,
  `purpose` varchar(50) NOT NULL,
  `amenity_id` int DEFAULT NULL,
  `date` date NOT NULL,
  `in_time` time NOT NULL,
  `out_time` time DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `society_id` int DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_attendance_amenity_id` (`amenity_id`),
  CONSTRAINT `fk_attendance_amenity`
    FOREIGN KEY (`amenity_id`) REFERENCES `amenities` (`amenity_id`)
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `attendance`
--

LOCK TABLES `attendance` WRITE;
/*!40000 ALTER TABLE `attendance` DISABLE KEYS */;
INSERT INTO `attendance`
  (`id`,`name`,`flat`,`member_id`,`purpose`,`date`,`in_time`,`out_time`,`created_at`,`society_id`)
VALUES (1,'Harikrishna','E8/107','5432','Gym','2026-11-28','13:16:56',NULL,'2026-11-28 07:46:56',1),(2,'Harikrishna','E8/107','5432','Gym','2026-11-28','13:19:29',NULL,'2026-11-28 07:49:29',1),(3,'Harikrishna','E8/107','5432','Gym','2026-11-28','13:19:32',NULL,'2026-11-28 07:49:32',1),(4,'Harikrishna','E8/107','5432','Gym','2026-11-28','13:20:01',NULL,'2026-11-28 07:50:01',1),(5,'pooja','e8107','6758','Gym','2026-11-28','13:20:43',NULL,'2026-11-28 07:50:43',1),(6,'Sanyukth','A-602','M004','Carroms','2026-11-28','18:12:39',NULL,'2026-11-28 12:42:38',1),(7,'Sanyukth','A-602','M004','Carroms','2026-11-28','18:14:34',NULL,'2026-11-28 12:44:33',1),(8,'Sanyukth','A-602','M004','Carroms','2026-11-28','18:17:44',NULL,'2026-11-28 12:47:43',1),(9,'Sanyukth','A-602','M004','Carroms','2026-11-28','18:18:25',NULL,'2026-11-28 12:48:24',1),(10,'Avyukth','A-602','M003','Swimming Pool','2026-11-28','19:04:04',NULL,'2026-11-28 13:34:03',1),(11,'Harikrishna','A-602','M002','Table Tennies','2026-11-28','19:44:43',NULL,'2026-11-28 14:14:42',1),(12,'Harikrishna','A-602','M002','GYM','2026-11-29','11:13:51','11:15:12','2026-11-29 05:43:51',NULL);
/*!40000 ALTER TABLE `attendance` ENABLE KEYS */;
UNLOCK TABLES;

UPDATE attendance a
JOIN amenities am
    ON LOWER(TRIM(a.purpose)) = LOWER(TRIM(am.amenity_name))
SET a.amenity_id = am.amenity_id
WHERE a.amenity_id IS NULL;

--
-- Table structure for table `residents`
--

DROP TABLE IF EXISTS `residents`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `residents` (
  `resident_id` varchar(50) NOT NULL,
  `name` varchar(100) NOT NULL,
  `flat` varchar(20) NOT NULL,
  `mobile` varchar(15) DEFAULT NULL,
  `password` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `resident_type` varchar(20) DEFAULT NULL,
  `status` varchar(20) DEFAULT 'pending',
  `society_id` int DEFAULT NULL,
  `owner_name` varchar(100) DEFAULT NULL,
  `owner_mobile` varchar(15) DEFAULT NULL,
  `is_admin` boolean NOT NULL DEFAULT FALSE,
  `is_super_admin` boolean NOT NULL DEFAULT FALSE,
  PRIMARY KEY (`resident_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `residents`
--

LOCK TABLES `residents` WRITE;
/*!40000 ALTER TABLE `residents` DISABLE KEYS */;
INSERT INTO `residents` (`resident_id`,`name`,`flat`,`mobile`,`created_at`,`resident_type`,`status`,`society_id`) VALUES ('558FC1E6','Neelesh','E8-108','9876543210','2026-11-28 13:47:23','Owner','approved',1),('55D14C6C','Neelesh','E8-108','9876543210','2026-11-28 13:49:59','Owner','pending',1),('A9EABF27','Varalakshmi','E8/107','9876543210','2026-11-29 06:52:51','Tenant','approved',1),('BFAF1CCE','Varalakshmi','E8/107','9876543210','2026-11-29 06:54:01','Tenant','pending',1),('D562A217','Varalakshmi','E8/107','9876543210','2026-11-29 06:53:53','Tenant','pending',1),('M001','Pooja','A-602','9876543210','2026-11-28 08:01:13',NULL,'pending',1),('M002','Harikrishna','A-602','9876543210','2026-11-28 08:01:36',NULL,'approved',1),('M003','Avyukth','A-602','9876543210','2026-11-28 08:01:46',NULL,'pending',1),('M004','Sanyukth','A-602','9876543210','2026-11-28 08:01:56',NULL,'pending',1);
/*!40000 ALTER TABLE `residents` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `announcements`
--

DROP TABLE IF EXISTS `announcements`;
CREATE TABLE `announcements` (
  `announcement_id` int NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `message` text NOT NULL,
  `created_by` varchar(50) DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `active` boolean DEFAULT TRUE,
  PRIMARY KEY (`announcement_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

--
-- Table structure for table `societies`
--

DROP TABLE IF EXISTS `societies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `societies` (
  `society_id` int NOT NULL AUTO_INCREMENT,
  `society_name` varchar(100) NOT NULL,
  `city` varchar(100) DEFAULT NULL,
  `admin_whatsapp` varchar(15) DEFAULT NULL,
  `status` varchar(20) DEFAULT 'ACTIVE',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`society_id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `societies`
--

LOCK TABLES `societies` WRITE;
/*!40000 ALTER TABLE `societies` DISABLE KEYS */;
INSERT INTO `societies` (`society_id`,`society_name`,`city`,`status`,`created_at`) VALUES (1,'Ivy Apartments','Pune','ACTIVE','2026-11-29 05:37:39');
/*!40000 ALTER TABLE `societies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `society_flats`
--

CREATE TABLE `society_flats` (
  `flat_id` int NOT NULL AUTO_INCREMENT,
  `society_id` int NOT NULL,
  `flat_number` varchar(20) NOT NULL,
  `is_active` boolean NOT NULL DEFAULT TRUE,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`flat_id`),
  UNIQUE KEY `uq_society_flat` (`society_id`,`flat_number`),
  CONSTRAINT `fk_society_flats_society`
    FOREIGN KEY (`society_id`) REFERENCES `societies` (`society_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-29 15:48:00
